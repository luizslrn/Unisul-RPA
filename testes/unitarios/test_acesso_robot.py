from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QLockFile

from unisul.robot import acesso, local, painel


class AcessoRobot(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name) / "Robot"
        self.enter_patch = patch.object(local, "pasta_robot", return_value=self.raiz)
        self.enter_patch.start()
        self.addCleanup(self.enter_patch.stop)

    def test_instancia_distinta_de_permissao(self):
        lock = local.bloquear("central")
        try:
            with self.assertRaises(BlockingIOError):
                local.bloquear("central")
        finally:
            lock.unlock()
        with (
            patch.object(QLockFile, "tryLock", return_value=False),
            patch.object(
                QLockFile, "error", return_value=QLockFile.LockError.PermissionError
            ),
        ):
            with self.assertRaises(PermissionError):
                local.bloquear("central")

    def test_nao_escreve_sinal_sem_permissao(self):
        with (
            patch.object(painel, "bloquear", side_effect=PermissionError),
            patch.object(painel, "pedir_janela") as pedido,
            patch.object(painel, "reparar_acesso") as reparar,
        ):
            with self.assertRaises(PermissionError):
                painel.ocupar_central(True)
            pedido.assert_not_called()
            reparar.assert_not_called()
            self.assertFalse(self.raiz.exists())

    def test_cancelar_preserva_acesso(self):
        with (
            patch.object(painel, "perguntar", return_value=False),
            patch.object(acesso, "reparar") as reparar,
        ):
            self.assertFalse(painel.reparar_acesso(None))
            reparar.assert_not_called()

    def test_reparo_limitado_ao_perfil(self):
        self.raiz.mkdir()
        with (
            patch.object(acesso, "pasta_validada", return_value=self.raiz),
            patch.object(
                acesso, "utilitario", return_value=b'"teste","S-1-5-21-123-1001"\r\n'
            ) as util,
        ):
            acesso.reparar()
            util.assert_called_with(
                "icacls.exe", str(self.raiz), "/grant", "*S-1-5-21-123-1001:(OI)M", "/L"
            )

    def test_sem_resposta_nao_inicia_segunda_central(self):
        with (
            patch.object(painel, "bloquear", side_effect=BlockingIOError),
            patch.object(painel, "pedir_janela", return_value=False),
        ):
            with self.assertRaisesRegex(OSError, "não respondeu"):
                painel.ocupar_central(False)
