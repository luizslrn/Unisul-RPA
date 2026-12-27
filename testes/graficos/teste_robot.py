"""Integração do painel com o Executor. Usar com um perfil de teste isolado."""

from datetime import datetime, timedelta
from time import monotonic
from unittest.mock import patch

from PySide6.QtCore import QDate, QTime
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from unisul.caminhos import RAIZ
from unisul.robot.agenda import UNICA
from unisul.robot.fila import CANCELADO, OK, Fila, instante
from unisul.robot.local import bloquear
from unisul.robot.painel import Cadastro, Painel


def esperar(condicao):
    limite = monotonic() + 35
    while not condicao():
        assert monotonic() < limite, "Tempo limite do teste"
        QTest.qWait(50)


def main():
    app = QApplication([])
    app.setApplicationName("Unisul RPA")
    app.setQuitOnLastWindowClosed(False)
    f = Fila(":memory:")
    w = Painel(f)
    w.notificar = False
    w.show()
    c = Cadastro(w, arquivo=str(RAIZ / "exemplos/robot024/conferencia.json"))
    c.agenda.tipo.setCurrentText(UNICA)
    futuro = datetime.now() + timedelta(minutes=5)
    c.agenda.data.setDate(QDate(futuro.year, futuro.month, futuro.day))
    c.agenda.hora.setTime(QTime(futuro.hour, futuro.minute))
    c.agenda.ativar.setChecked(True)
    with patch("unisul.robot.painel.perguntar", return_value=True):
        c.salvar()
    assert c.result() and f.fluxo(c.chave)["ativo"]
    outro = Cadastro(w, arquivo=str(RAIZ / "exemplos/previa016/soma.json"))
    outro.salvar()
    assert outro.result()
    w.pausar()
    with f.db:
        f.db.execute("UPDATE fluxos SET proxima=? WHERE ativo=1", (instante(),))
    w.tick()
    f.enfileirar(outro.chave)
    assert not w.motor.tarefa and len(f.tarefas()) == 2
    w.pausar()
    lock = bloquear("executor")
    w.tick()
    assert not w.motor.tarefa
    lock.unlock()
    w.tick()
    esperar(lambda: len(f.tarefas(True)) == 2)
    b, a = f.tarefas(True)
    assert a["estado"] == b["estado"] == OK, (dict(a), dict(b))
    assert a["origem"] == "Agenda" and "3 registro" in a["mensagem"]
    assert b["inicio"] >= a["fim"]
    f.enfileirar(c.chave)
    w.tick()
    esperar(lambda: w.motor.ultimo.get("evento") == "passo")
    w.parar.click()
    esperar(lambda: not w.motor.tarefa)
    assert f.tarefas(True)[0]["estado"] == CANCELADO, dict(f.tarefas(True)[0])
    assert f.fluxo(c.chave)["bloqueado"]
    w.relogio.stop()
    w.hide()
    f.db.close()
    print(
        "OK • agendamento, pausa, trava, dois processos em sequência, três pedidos e parada"
    )


if __name__ == "__main__":
    main()
