"""Escolher os anexos de uma consulta: quem, quando, quantos, de que tipo e de que tamanho. Funções puras."""
import struct
import unittest
import zlib

from auxiliar import AGORA, MIN, msg
from atento import anexos as an

CFG = {"anexos": ["imagem", "pdf"], "max_anexos": 3, "anexo_max_bytes": 5 * 1024 * 1024,
       "anexo_max_pixels": 25_000_000, "anexos_janela_s": 300}


def com_anexo(m, idx, tipo="image", presenca="presente", tamanho=1000, id_=None):
    anexo = {"id": id_ if id_ is not None else f"x{idx}", "tipo": tipo, "tamanho": tamanho, "nomeOriginal": None, "presenca": presenca,
             "caminho": None, "transcricao": None}
    return {**m, "anexos": [*m.get("anexos", []), anexo]}


def m_(i, autor, minutos, texto="oi", **kw):
    return msg(i, autor, texto, minutos, **kw)


def escolher(cfg, cands, msgs):
    return an.escolher({**CFG, **cfg}, cands, msgs)


def ids(lista):
    return [a["id"] for a in lista]


class QuemEQuando(unittest.TestCase):
    def test_anexo_da_propria_mensagem_da_candidata_entra(self):
        c = com_anexo(m_(1, "a1", 3, "@111 o que é isso?"), 1)
        r = escolher({}, [c], [c])
        self.assertEqual(ids(r["entregues"]), ["x1"])
        self.assertEqual(r["entregues"][0]["para"], ["m1"])

    def test_imagem_anterior_da_mesma_pessoa_dentro_da_janela_entra_e_a_depois_nao(self):
        antes = com_anexo(m_(1, "a1", 4), 1)
        cand = m_(2, "a1", 3, "@111 e isso?")
        depois = com_anexo(m_(3, "a1", 2), 3)
        r = escolher({}, [cand], [antes, cand, depois])
        self.assertEqual(ids(r["entregues"]), ["x1"])

    def test_janela_conta_do_instante_da_candidata_para_tras_e_estourada_fica_fora(self):
        velha = com_anexo(m_(1, "a1", 10), 1)   # 7 minutos antes da candidata
        cand = m_(2, "a1", 3, "@111")
        self.assertEqual(escolher({}, [cand], [velha, cand])["entregues"], [])
        dentro = com_anexo(m_(1, "a1", 7.9), 1)  # 4,9 minutos antes
        self.assertEqual(ids(escolher({}, [cand], [dentro, cand])["entregues"]), ["x1"])

    def test_outra_pessoa_nao_entra_e_autor_nulo_nunca_casa(self):
        outro = com_anexo(m_(1, "a2", 4), 1)
        cand = m_(2, "a1", 3, "@111")
        self.assertEqual(escolher({}, [cand], [outro, cand])["entregues"], [])
        nulo1, nulo2 = com_anexo(m_(1, None, 4), 1), m_(2, None, 3, "@111")
        r = escolher({}, [nulo2], [nulo1, nulo2])
        self.assertEqual(r["entregues"], [])

    def test_autor_nulo_na_candidata_ainda_leva_o_anexo_da_propria_mensagem(self):
        cand = com_anexo(m_(2, None, 3, "@111"), 2)
        self.assertEqual(ids(escolher({}, [cand], [cand])["entregues"]), ["x2"])

    def test_a_mesma_imagem_serve_a_duas_candidatas_da_mesma_pessoa_e_conta_uma_vez(self):
        img = com_anexo(m_(1, "a1", 5), 1)
        c1, c2 = m_(2, "a1", 4, "@111 um"), m_(3, "a1", 3, "@111 dois")
        r = escolher({}, [c1, c2], [img, c1, c2])
        self.assertEqual(ids(r["entregues"]), ["x1"])
        self.assertEqual(sorted(r["entregues"][0]["para"]), ["m2", "m3"])


class Cota(unittest.TestCase):
    def test_uma_por_candidata_primeiro_a_mais_nova_antes(self):
        a1, a2 = com_anexo(m_(1, "a1", 5), 1), com_anexo(m_(2, "a1", 4.5), 2)
        b1 = com_anexo(m_(3, "a2", 3), 3)
        c1, c2 = m_(4, "a1", 2, "@111 eu"), m_(5, "a2", 1, "@111 e eu")
        r = escolher({"max_anexos": 2}, [c1, c2], [a1, a2, b1, c1, c2])
        # c2 é a mais nova: b1 primeiro; depois a mais nova de c1 (x2); x1 fica de fora pela cota
        self.assertEqual(ids(r["entregues"]), ["x3", "x2"])
        self.assertEqual([(o["id"], o["motivo"]) for o in r["omitidos"]], [("x1", "além do limite por consulta")])

    def test_max_anexos_um_e_dois_com_tres_candidatas_a_mais_nova_ganha(self):
        imgs = [com_anexo(m_(i, f"a{i}", 6 - i), i) for i in (1, 2, 3)]
        cands = [m_(10 + i, f"a{i}", 1 - i / 10, "@111") for i in (1, 2, 3)]
        r1 = escolher({"max_anexos": 1}, cands, imgs + cands)
        self.assertEqual(ids(r1["entregues"]), ["x3"])
        r2 = escolher({"max_anexos": 2}, cands, imgs + cands)
        self.assertEqual(ids(r2["entregues"]), ["x3", "x2"])

    def test_candidata_sem_anexo_nao_gasta_cota(self):
        img = com_anexo(m_(1, "a1", 3), 1)
        c1, c2 = m_(2, "a1", 2, "@111"), m_(3, "a2", 1, "@111")
        r = escolher({"max_anexos": 1}, [c1, c2], [img, c1, c2])
        self.assertEqual(ids(r["entregues"]), ["x1"])

    def test_a_mensagem_do_anexo_e_devolvida_para_entrar_na_janela_do_pedido(self):
        img = com_anexo(m_(1, "a1", 4), 1)
        cand = m_(2, "a1", 3, "@111")
        r = escolher({}, [cand], [img, cand])
        self.assertEqual(r["entregues"][0]["mensagemId"], "m1")


class Tipo(unittest.TestCase):
    def omitidos(self, cfg, **anexo):
        c = com_anexo(m_(1, "a1", 3, "@111"), 1, **anexo)
        r = escolher(cfg, [c], [c])
        return [(o["id"], o["motivo"]) for o in r["omitidos"]], ids(r["entregues"])

    def test_so_presente_entra_e_o_resto_e_omitido_dizendo_que_nao_chegou(self):
        self.assertEqual(self.omitidos({}, presenca="nunca-obtido"), ([("x1", "não chegou")], []))
        self.assertEqual(self.omitidos({}, presenca="descartado"), ([("x1", "não chegou")], []))

    def test_tamanho_nulo_ou_acima_do_teto_e_omitido_antes_de_baixar(self):
        self.assertEqual(self.omitidos({}, tamanho=None), ([("x1", "grande demais ou sem tamanho")], []))
        self.assertEqual(self.omitidos({}, tamanho=5 * 1024 * 1024 + 1), ([("x1", "grande demais ou sem tamanho")], []))
        self.assertEqual(self.omitidos({}, tamanho=5 * 1024 * 1024)[1], ["x1"])

    def test_tipos_nao_aceitos_sao_omitidos_com_motivo_e_audio_figurinha_ficam_de_fora_da_conversa(self):
        for tipo in ("video", "other"):
            self.assertEqual(self.omitidos({}, tipo=tipo), ([("x1", "tipo não aceito")], []))
        self.assertEqual(self.omitidos({}, tipo="audio"), ([], []))
        self.assertEqual(self.omitidos({}, tipo="sticker"), ([], []))

    def test_image_exige_imagem_na_lista_e_document_exige_pdf_ou_imagem(self):
        self.assertEqual(self.omitidos({"anexos": ["pdf"]}, tipo="image"), ([("x1", "tipo não aceito")], []))
        self.assertEqual(self.omitidos({"anexos": ["imagem"]}, tipo="document")[1], ["x1"])  # foto mandada como documento
        self.assertEqual(self.omitidos({"anexos": ["pdf"]}, tipo="document")[1], ["x1"])


class OmitidosParaOPlanoC(unittest.TestCase):
    def test_o_omitido_traz_presenca_mensagem_e_instante_para_decidir_a_espera(self):
        c = com_anexo(m_(1, "a1", 3, "@111"), 1, presenca="nunca-obtido")
        o = escolher({}, [c], [c])["omitidos"][0]
        self.assertEqual((o["id"], o["motivo"], o["presenca"], o["mensagemId"], o["ocorridaEm"], o["para"]),
                         ("x1", "não chegou", "nunca-obtido", "m1", AGORA - 3 * MIN, ["m1"]))

    def test_o_omitido_pela_cota_tambem(self):
        a, b = com_anexo(m_(1, "a1", 4), 1), com_anexo(m_(2, "a1", 3.5), 2)
        c = m_(3, "a1", 3, "@111")
        r = escolher({"max_anexos": 1}, [c], [a, b, c])
        self.assertEqual([(o["id"], o["presenca"], o["mensagemId"]) for o in r["omitidos"]], [("x1", "presente", "m1")])


class Hostil(unittest.TestCase):
    def test_id_de_anexo_malformado_e_omitido_e_nunca_vai_a_linha_de_comando(self):
        for ruim in ("../x", "a b; touch y", "-rf", "a\nb", "", "x" * 200, "a/b", "$(x)"):
            c = com_anexo(m_(1, "a1", 3, "@111"), 1, id_=ruim)
            r = escolher({}, [c], [c])
            self.assertEqual(r["entregues"], [], ruim)
            self.assertEqual([o["motivo"] for o in r["omitidos"]], ["identificador inválido"], ruim)

    def test_id_de_uuid_e_aceito(self):
        c = com_anexo(m_(1, "a1", 3, "@111"), 1, id_="00000000-0000-4000-8000-000000000001")
        self.assertEqual(len(escolher({}, [c], [c])["entregues"]), 1)

    def test_o_nome_do_temporario_e_gerado_e_nome_original_nunca_e_lido(self):
        c = com_anexo(m_(1, "a1", 3, "@111"), 1)
        c["anexos"][0]["nomeOriginal"] = "../../etc/passwd; touch x"
        r = escolher({}, [c], [c])
        self.assertNotIn("nomeOriginal", r["entregues"][0])
        self.assertNotIn("passwd", repr(r))
        self.assertEqual(an.nome_do_temporario(1, "png"), "anexo-1.png")
        self.assertEqual(an.nome_do_temporario(3, "pdf"), "anexo-3.pdf")


def png(w, h, dados=b""):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0) \
        + struct.pack(">I", zlib.crc32(b"IHDR" + struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))) + dados


def jpeg(w, h):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, h, w, 1) + b"\x01\x11\x00"
    return b"\xff\xd8\xff\xe0" + struct.pack(">H", 4) + b"JF" + sof + b"\xff\xd9"


def webp_vp8x(w, h):
    corpo = b"VP8X" + struct.pack("<I", 10) + b"\0\0\0\0" + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", len(corpo) + 4) + b"WEBP" + corpo


def webp_vp8(w, h):
    corpo = b"VP8 " + struct.pack("<I", 10) + b"\0\0\0" + b"\x9d\x01\x2a" + struct.pack("<HH", w, h)
    return b"RIFF" + struct.pack("<I", len(corpo) + 4) + b"WEBP" + corpo


def webp_vp8l(w, h):
    bits = (w - 1) | ((h - 1) << 14)
    corpo = b"VP8L" + struct.pack("<I", 5) + b"\x2f" + struct.pack("<I", bits)
    return b"RIFF" + struct.pack("<I", len(corpo) + 4) + b"WEBP" + corpo


class PelosBytes(unittest.TestCase):
    def test_webp_com_perda_sem_perda_e_estendido(self):
        self.assertEqual(an.dimensoes(webp_vp8(640, 480)), (640, 480))
        self.assertEqual(an.dimensoes(webp_vp8l(1024, 768)), (1024, 768))
        self.assertEqual(an.dimensoes(webp_vp8x(300, 200)), (300, 200))

    def test_imagem_de_dimensao_zero_nao_passa(self):
        self.assertFalse(an.dentro_do_teto_de_pixels(png(0, 0), 25_000_000))
        self.assertFalse(an.dentro_do_teto_de_pixels(png(0, 500), 25_000_000))

    def test_jpeg_hostil_com_megabytes_antes_do_marcador_nao_se_percorre_inteiro(self):
        import time
        enchimento = b"\xff" * (4 * 1024 * 1024)
        hostil = b"\xff\xd8" + enchimento + b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, 10, 10, 1) + b"\x01\x11\x00"
        ini = time.monotonic()
        self.assertIsNone(an.dimensoes(hostil))
        self.assertLess(time.monotonic() - ini, 1)

    def test_tipo_pelas_assinaturas(self):
        self.assertEqual(an.tipo_pelos_bytes(b"%PDF-1.4\n"), "pdf")
        self.assertEqual(an.tipo_pelos_bytes(png(2, 2)), "png")
        self.assertEqual(an.tipo_pelos_bytes(jpeg(2, 2)), "jpeg")
        self.assertEqual(an.tipo_pelos_bytes(webp_vp8x(2, 2)), "webp")
        self.assertIsNone(an.tipo_pelos_bytes(b"GIF89a....."))
        self.assertIsNone(an.tipo_pelos_bytes(b"texto qualquer"))
        self.assertIsNone(an.tipo_pelos_bytes(b""))

    def test_pdf_so_vale_com_a_assinatura_no_inicio(self):
        self.assertIsNone(an.tipo_pelos_bytes(b"x%PDF-1.4"))

    def test_dimensoes_do_cabecalho(self):
        self.assertEqual(an.dimensoes(png(60000, 60000)), (60000, 60000))
        self.assertEqual(an.dimensoes(jpeg(640, 480)), (640, 480))
        self.assertEqual(an.dimensoes(webp_vp8x(1920, 1080)), (1920, 1080))

    def test_cabecalho_truncado_ou_estranho_nao_tem_dimensao(self):
        self.assertIsNone(an.dimensoes(png(10, 10)[:20]))
        self.assertIsNone(an.dimensoes(b"\xff\xd8\xff\xe0\x00\x04JF"))
        self.assertIsNone(an.dimensoes(b"nao e imagem"))

    def test_pixels_acima_do_teto_sao_recusados_e_dimensao_desconhecida_tambem(self):
        self.assertTrue(an.dentro_do_teto_de_pixels(png(5000, 5000), 25_000_000))
        self.assertFalse(an.dentro_do_teto_de_pixels(png(5001, 5000), 25_000_000))
        self.assertFalse(an.dentro_do_teto_de_pixels(png(60000, 60000), 25_000_000))
        self.assertFalse(an.dentro_do_teto_de_pixels(png(10, 10)[:20], 25_000_000))


if __name__ == "__main__":
    unittest.main()
