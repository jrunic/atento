"""Limite Total: o contador compartilhado, a trava e a precedência entre as guardas."""
import fcntl
import os
import subprocess
import sys
import tempfile
import unittest

from atento.envio import UMA_HORA_MS, decidir_envio, identificador_de_envio
from atento.erros import ErroAtento
from atento.limite_total import NOME_DA_TRAVA, NOME_DO_CONTADOR, LimiteTotal
from auxiliar import AGORA, ENVIA

SRC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = os.path.join(d.name, "estado")

    def total(self, teto=3, restante=lambda: 5.0):
        return LimiteTotal(self.base, teto, restante)


class Contador(Base):
    def test_vazio_tem_todas_as_vagas(self):
        t = self.total(3)
        self.assertEqual((t.vagas(AGORA), t.cheio(AGORA)), (3, False))

    def test_registrar_gasta_vaga_ate_encher(self):
        t = self.total(2)
        t.registrar(AGORA)
        self.assertEqual(t.vagas(AGORA), 1)
        t.registrar(AGORA + 1)
        self.assertEqual((t.vagas(AGORA + 1), t.cheio(AGORA + 1)), (0, True))

    def test_so_a_ultima_hora_conta_e_o_resto_sai_do_arquivo(self):
        t = self.total(2)
        t.registrar(AGORA)
        t.registrar(AGORA + 10)
        depois = AGORA + UMA_HORA_MS + 5
        self.assertEqual(t.vagas(depois), 1)  # o primeiro saiu da hora, o segundo ainda não
        t.registrar(depois)
        with open(os.path.join(self.base, NOME_DO_CONTADOR)) as f:
            self.assertEqual(f.read(), f"[{AGORA + 10}, {depois}]")

    def test_arquivo_so_do_usuario(self):
        self.total().registrar(AGORA)
        self.assertEqual(oct(os.stat(os.path.join(self.base, NOME_DO_CONTADOR)).st_mode & 0o777), "0o600")

    def test_contador_ilegivel_e_erro_e_nao_vaga_livre(self):
        os.makedirs(self.base)
        for lixo in ("{não é json", '{"a": 1}', '["x"]', "[true]"):
            with open(os.path.join(self.base, NOME_DO_CONTADOR), "w") as f:
                f.write(lixo)
            with self.subTest(lixo=lixo), self.assertRaises(ErroAtento):
                self.total().vagas(AGORA)


class Trava(Base):
    def test_trava_presa_por_outro_impede_o_registro_dentro_do_prazo(self):
        os.makedirs(self.base)
        fd = os.open(os.path.join(self.base, NOME_DA_TRAVA), os.O_WRONLY | os.O_CREAT, 0o600)
        self.addCleanup(lambda: os.close(fd) if fd is not None else None)
        fcntl.flock(fd, fcntl.LOCK_EX)
        restantes = iter([0.5, 0.3, 0.0])
        t = self.total(restante=lambda: next(restantes))
        with self.assertRaises(ErroAtento) as ctx:
            with t.trava():
                t.registrar(AGORA)  # não pode chegar aqui
        self.assertIn("trava", str(ctx.exception))
        self.assertFalse(os.path.exists(os.path.join(self.base, NOME_DO_CONTADOR)))

    def test_solta_a_trava_e_a_proxima_passa(self):
        t = self.total()
        with t.trava():
            t.registrar(AGORA)
        with t.trava():
            t.registrar(AGORA + 1)
        self.assertEqual(t.vagas(AGORA + 1), 1)

    def test_a_trava_solta_mesmo_quando_o_bloco_levanta(self):
        t = self.total()
        with self.assertRaises(RuntimeError):
            with t.trava():
                raise RuntimeError("falha no pedido")
        with t.trava():
            pass

    def test_processos_em_corrida_nunca_passam_do_teto(self):
        codigo = (
            "import sys, time\n"
            "from atento.limite_total import LimiteTotal\n"
            "t = LimiteTotal(sys.argv[1], 3, lambda: 20.0)\n"
            "with t.trava():\n"
            "    ok = not t.cheio(1000)\n"
            "    time.sleep(0.05)\n"
            "    if ok:\n"
            "        t.registrar(1000)\n"
            "print('1' if ok else '0')\n")
        env = {**os.environ, "PYTHONPATH": SRC}
        procs = [subprocess.Popen([sys.executable, "-c", codigo, self.base], stdout=subprocess.PIPE, text=True, env=env)
                 for _ in range(8)]
        saidas = [p.communicate()[0].strip() for p in procs]
        self.assertEqual(sorted(saidas), ["0"] * 5 + ["1"] * 3)
        self.assertEqual(self.total(3).vagas(1000), 0)


class Precedencia(unittest.TestCase):
    def estado(self, **extra):
        return {"envios_hora": [], "enviados": {}, **extra}

    def decide(self, estado, parado=False, total_cheio=False, cfg=ENVIA):
        return decidir_envio(cfg, estado, "m1", AGORA, parado, total_cheio)

    def test_sem_nada_cheio_envia(self):
        self.assertEqual(self.decide(self.estado()), "enviar")

    def test_limite_total_cheio_descarta(self):
        self.assertEqual(self.decide(self.estado(), total_cheio=True), "limite_total")

    def test_limite_do_grupo_vem_antes_do_total(self):
        cheio = self.estado(envios_hora=[AGORA - 1] * ENVIA["max_respostas_hora"])
        self.assertEqual(self.decide(cheio, total_cheio=True), "limite")

    def test_parada_vem_antes_dos_dois_limites(self):
        cheio = self.estado(envios_hora=[AGORA - 1] * ENVIA["max_respostas_hora"])
        self.assertEqual(self.decide(cheio, parado=True, total_cheio=True), "parar")

    def test_ja_pedida_pula_mesmo_com_tudo_cheio(self):
        ja = self.estado(enviados={identificador_de_envio(ENVIA, "m1"): AGORA - 5})
        self.assertEqual(self.decide(ja, parado=True, total_cheio=True), "pular")
