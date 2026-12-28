import unittest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QColor, QPainter
from unisul.sistema.inteligente import escolher, imagens_escaladas, recorte, LADOS
from unisul.sistema.tela import Ausente
from unisul.motor.fluxo import novo, validar


class Alvos(unittest.TestCase):
    def test_intersecao(self):
        a = QRect(60, 20, 20, 20)
        b = QRect(100, 20, 20, 20)
        linha = [QRect(0, 20, 20, 20)]
        coluna = [QRect(100, 0, 20, 18)]
        with self.assertRaises(ValueError):
            escolher([a, b], linha, LADOS[0])
        self.assertEqual(escolher([a, b], linha, LADOS[0], coluna, LADOS[2]), b)
        with self.assertRaises(Ausente):
            escolher([a, b], linha, LADOS[0], [], LADOS[2])

    def test_sessao_redimensionada(self):
        alvo = QImage(60, 28, QImage.Format_RGB32)
        alvo.fill(QColor("white"))
        p = QPainter(alvo)
        p.fillRect(6, 4, 15, 15, QColor("red"))
        p.fillRect(30, 10, 18, 14, QColor("black"))
        p.end()
        img = QImage(300, 200, QImage.Format_RGB32)
        img.fill(QColor("gray"))
        for i in (1, 2):
            p = QPainter(img)
            p.drawImage(
                i * 90,
                70,
                alvo.scaled(75, 35, Qt.IgnoreAspectRatio, Qt.SmoothTransformation),
            )
            p.end()
            self.assertEqual(len(imagens_escaladas(img, recorte(alvo))), i)

    def test_json(self):
        p = dict(
            novo("smart"),
            texto="Salvar",
            segunda_ancora="Total",
            segundo_lado="Acima",
            ajustar_escala=True,
        )
        self.assertEqual(validar([p])[0], p)
        with self.assertRaises(ValueError):
            validar([dict(p, segundo_lado="inexistente")])
