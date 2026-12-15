import datetime
import json
import os
import tempfile
import unittest

from atento import estado as es
from atento import trilha as tr


class Trilha(unittest.TestCase):
    def linhas(self, *idades_dias):
        agora = datetime.datetime(2026, 10, 24, tzinfo=datetime.timezone.utc)
        return agora, [json.dumps({"em": (agora - datetime.timedelta(days=i)).isoformat(), "n": i}) + "\n"
                       for i in idades_dias]

    def test_poda_so_o_que_passou_de_30_dias_e_so_quando_o_arquivo_cresceu(self):
        agora, linhas = self.linhas(1, 10, 31, 90)
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "decisoes.jsonl")
            with open(arq, "w") as f:
                f.writelines(linhas)
            self.assertEqual(tr.podar_trilha(arq, agora), 0)
            with open(arq) as f:
                self.assertEqual(len(f.readlines()), 4)
            self.assertEqual(tr.podar_trilha(arq, agora, limite_bytes=1), 2)
            with open(arq) as f:
                restantes = [json.loads(x)["n"] for x in f]
            self.assertEqual(restantes, [1, 10])
            self.assertEqual(os.stat(arq).st_mode & 0o777, 0o600)

    def test_arquivo_ausente_nao_e_erro(self):
        self.assertEqual(tr.podar_trilha("/nao/existe.jsonl", datetime.datetime.now(datetime.timezone.utc)), 0)
