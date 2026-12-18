"""A repetição de um dia aponta as mesmas Candidatas que o Tick real aponta nos mesmos instantes.

O Tick roda de verdade (função `tick`, estado em memória, a cada passo) sobre um malote falso que serve o tempo: o
Diário traz o que chegou desde o passo anterior e a Janela, o que ocorreu até o passo. A repetição lê o dia de uma vez.
"""
import unittest

from atento.repeticao import repetir
from atento.tick import tick
from auxiliar import CFG, MIN, Fake
from test_repeticao import FIM, INI, Mundo, m

PASSO = MIN


class RelogioFake(Fake):
    """O Fake do Tick com tempo: o que o malote serve depende do instante do passo."""

    def __init__(self, todas, **kw):
        super().__init__(todas, decisao={"respostas": [], "silencio": []}, **kw)
        self.todas, self.agora, self.anterior = todas, INI, INI

    def _janela(self, desde_ms):
        self.chamadas.append(("janela", desde_ms))
        return [x for x in self.todas if desde_ms <= x["ocorridaEm"] <= self.agora]

    def _diario(self, marcador):
        novas = [x for x in self.todas if self.anterior < x["ocorridaEm"] <= self.agora]
        return {"chegadas": [{"tipo": "mensagem", "mensagemId": x["id"]} for x in novas],
                "proximo": "m1", "ultima": True}


def dia_sintetico():
    """O dia que exercita o que importa: marcação, citação, nome, continuação, teto do Lote, Debounce na fronteira,
    Fala própria, mensagem comum e mensagem anterior ao início do dia."""
    msgs = [m(0, "a1", "@111 era de ontem", -30),
            m(1, "a1", "pergunta @111", 4), m(2, "p-tel", "bom dia", 5), m(3, "a1", "e a segunda parte?", 8),
            m(4, "a2", "concordo", 9, citacao={"autorId": "p-tel"}),
            m(5, "a3", "persona, ajuda?", 15), m(6, "a3", "só conversa", 16)]
    msgs += [m(10 + i, f"b{i}", "@111 oi", 20 + i * 0.01) for i in range(1, 6)]  # cinco no mesmo instante: o teto é 3
    msgs += [m(30, "a4", "@111 na fronteira", 40.25), m(31, "a5", "@111 um segundo depois", 40.2667),
             m(32, "a1", "@111 a última", 100)]
    return msgs


def candidatas_do_tick(todas, fim_ms):
    cfg = {**CFG}
    estado = {"cursor": {"marcador": "m1", "em_ms": INI}, "vistas": [x["id"] for x in todas if x["ocorridaEm"] < INI]}
    fake = RelogioFake(todas)
    cands, descartadas = {}, {}
    for agora in range(INI, fim_ms, PASSO):
        fake.agora, antes = agora, len(fake.registros)
        tick(cfg, estado, fake.bordas(), agora)
        fake.anterior = agora
        for e in fake.registros[antes:]:  # cada evento leva o instante do passo em que o Tick o registrou
            if e["evento"] == "omitida":
                cands[e["id"]] = (e["tipo"], agora)
            elif e["evento"] == "descartada":
                descartadas[e["id"]] = (e["motivo"], agora)
    return cands, descartadas


class Equivalencia(unittest.TestCase):
    def test_as_candidatas_e_os_descartes_sao_os_do_tick(self):
        todas = dia_sintetico()
        fim = INI + 3 * 60 * MIN
        r = repetir(CFG, todas, INI, fim, Mundo().bordas(), passo_ms=PASSO)
        da_repeticao = {c["id"]: (c["tipo"], c["consultada_em_ms"]) for c in r["candidatas"]}
        descartes = {d["id"]: (d["motivo"], d["consultada_em_ms"]) for d in r["descartadas"]}
        do_tick, descartes_do_tick = candidatas_do_tick(todas, fim)
        self.assertEqual(len(do_tick), 10)  # o Tick aponta Candidatas de verdade
        self.assertEqual(da_repeticao, do_tick)  # as mesmas, com o mesmo Gatilho, no mesmo passo
        self.assertEqual(descartes, descartes_do_tick)

    def test_o_dia_exercita_o_que_a_equivalencia_promete(self):
        """Sem isto, a equivalência passaria vazia com um dia que não exercita nada."""
        r = repetir(CFG, dia_sintetico(), INI, INI + 3 * 60 * MIN, None, passo_ms=PASSO, com_modelo=False)
        tipos = {c["tipo"] for c in r["candidatas"]}
        self.assertEqual(tipos, {"marcacao", "citacao", "nome", "continuacao"})
        self.assertEqual([(d["id"], d["motivo"]) for d in r["descartadas"]], [("m11", "acima do teto do lote"),
                                                                              ("m12", "acima do teto do lote")])
        ids = {c["id"] for c in r["candidatas"]}
        self.assertNotIn("m0", ids)    # anterior ao início do dia
        self.assertNotIn("m2", ids)    # Fala própria
        self.assertNotIn("m6", ids)    # conversa sem gatilho
        self.assertIn("m30", ids)      # exatamente na fronteira do Debounce
        self.assertIn("m31", ids)      # um segundo depois da fronteira, no passo seguinte
        horas = {c["id"]: c["consultada_em_ms"] for c in r["candidatas"]}
        self.assertEqual(horas["m31"] - horas["m30"], PASSO)


if __name__ == "__main__":
    unittest.main()
