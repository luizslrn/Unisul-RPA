"""O instalador usa os hosts gráficos. O ZIP também funciona sem eles."""

import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import atualizar
from instalador.windows.icones import PASTA, TAMANHOS
from unisul.robot import login
from unisul.sistema import identidade


class Instaladores(unittest.TestCase):
    def test_icones(self):
        arquivos = set()
        for nome in ("unisul", "robot", "instalador"):
            dados = (PASTA / f"{nome}.ico").read_bytes()
            arquivos.add(dados)
            self.assertEqual(struct.unpack_from("<HHH", dados), (0, 1, len(TAMANHOS)))
            for i, n in enumerate(TAMANHOS):
                x, y, _, _, _, bpp, tam, pos = struct.unpack_from(
                    "<BBBBHHII", dados, 6 + 16 * i
                )
                self.assertEqual((x or 256, y or 256, bpp), (n, n, 32))
                self.assertEqual(dados[pos : pos + 4], b"\x89PNG")
                self.assertLessEqual(pos + tam, len(dados))
        self.assertEqual(len(arquivos), 3)

    def test_robot_instalado_e_portatil(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            with (
                patch.object(identidade, "RAIZ", raiz),
                patch.object(login, "RAIZ", raiz),
                patch("sys.platform", "win32"),
            ):
                self.assertEqual(identidade.comando_robot()[-1], "unisul.robot")
                exe = raiz / "Unisul.Robot.exe"
                exe.touch()
                self.assertEqual(identidade.comando_robot(), [str(exe)])
                self.assertEqual(login.comando(), [str(exe), "--robot-login"])

    def test_reiniciar_instalacao(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            exe = raiz / "Unisul.Studio.exe"
            exe.touch()
            with patch("sys.platform", "win32"), patch("subprocess.Popen") as criar:
                atualizar.abrir(raiz, raiz / "versao-1")
                self.assertEqual(criar.call_args.args[0], [str(exe)])
                self.assertEqual(
                    criar.call_args.kwargs["env"]["UNISUL_REINICIO"], "versao-1"
                )
