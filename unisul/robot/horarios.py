"""Edição e prévia da ocorrência no horário local."""

from datetime import datetime

from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QSpinBox,
    QTimeEdit,
    QWidget,
)

from unisul.studio.estilo import label

from .agenda import INTERVALO, LOGIN, MANUAL, MENSAL, SEMANAL, TIPOS, UNICA, proxima
from .fila import instante


class Horarios(QWidget):
    def __init__(self, regra, ativo):
        super().__init__()
        form = self.form = QFormLayout(self)
        form.setVerticalSpacing(14)
        self.tipo = QComboBox()
        self.tipo.addItems(TIPOS)
        self.tipo.setCurrentText(regra.get("tipo", MANUAL))
        self.ativar = QCheckBox("Ativar agendamento")
        self.ativar.setChecked(ativo)
        self.data = QDateEdit(
            QDate.fromString(regra.get("data", ""), "yyyy-MM-dd")
            if regra
            else QDate.currentDate()
        )
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.data.setCalendarPopup(True)
        self.hora = QTimeEdit(
            QTime.fromString(regra["hora"], "HH:mm")
            if regra
            else QTime.currentTime().addSecs(300)
        )
        self.hora.setDisplayFormat("HH:mm")
        self.semana = QComboBox()
        self.semana.addItems(
            ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
        )
        self.semana.setCurrentIndex(regra.get("semana", 0))
        self.dia = QSpinBox()
        self.dia.setRange(1, 31)
        self.dia.setValue(regra.get("dia", 1))
        self.minutos = QSpinBox()
        self.minutos.setRange(1, 10080)
        self.minutos.setValue(regra.get("minutos", 30))
        for nome, w in [
            ("Frequência", self.tipo),
            ("Data", self.data),
            ("Dia da semana", self.semana),
            ("Dia do mês", self.dia),
            ("Hora local", self.hora),
            ("Minutos", self.minutos),
        ]:
            form.addRow(nome, w)
        form.addRow(self.ativar)
        self.info = label("", "hint", True)
        form.addRow(self.info)
        form.addRow(
            label(
                "O Robot precisa estar aberto ou na bandeja. Atrasos acima de 1 minuto exigem revisão. Ocorrências repetidas durante uma tarefa ativa não se acumulam.",
                "hint",
                True,
            )
        )
        for sinal in [
            self.tipo.currentTextChanged,
            self.data.dateChanged,
            self.hora.timeChanged,
            self.semana.currentIndexChanged,
            self.dia.valueChanged,
            self.minutos.valueChanged,
            self.ativar.toggled,
        ]:
            sinal.connect(self.atualizar)
        self.atualizar()

    def dados(self):
        tipo = self.tipo.currentText()
        regra = dict(
            tipo=tipo,
            hora=self.hora.time().toString("HH:mm"),
            data=self.data.date().toString("yyyy-MM-dd"),
            minutos=self.minutos.value(),
            semana=self.semana.currentIndex(),
            dia=self.dia.value(),
        )
        ativo = tipo != MANUAL and self.ativar.isChecked()
        prox = proxima(regra, datetime.now()) if ativo else None
        if ativo and tipo == UNICA and not prox:
            raise ValueError("Escolha uma data e hora futuras.")
        return regra, ativo, instante(prox) if prox else None

    def atualizar(self, *_):
        t = self.tipo.currentText()
        for w, sim in [
            (self.data, t == UNICA),
            (self.hora, t not in (MANUAL, INTERVALO, LOGIN)),
            (self.dia, t == MENSAL),
            (self.semana, t == SEMANAL),
            (self.minutos, t == INTERVALO),
            (self.ativar, t != MANUAL),
        ]:
            self.form.setRowVisible(w, sim)
        msg = {
            MENSAL: "Meses sem o dia escolhido serão ignorados.",
            LOGIN: "Ative a abertura ao iniciar sessão em Preferências.",
            MANUAL: "Use Executar para iniciar manualmente.",
        }.get(t, "")
        try:
            _, ativo, prox = self.dados()
            if prox:
                msg += " Próxima execução em " + datetime.fromisoformat(prox).strftime(
                    "%d/%m/%Y às %H:%M:%S"
                )
            elif not ativo and t != MANUAL:
                msg += " Agendamento desativado."
        except ValueError as exc:
            msg = str(exc)
        self.info.setText(msg.strip())
