"""Horário civil da máquina. A próxima ocorrência é sempre posterior ao corte."""

from datetime import datetime, time, timedelta

MANUAL, UNICA, DIARIA, UTEIS, SEMANAL, MENSAL, INTERVALO, LOGIN = TIPOS = (
    "Manual",
    "Uma vez",
    "Diariamente",
    "Dias úteis",
    "Semanalmente",
    "Mensalmente",
    "A cada intervalo",
    "Ao iniciar sessão",
)


def proxima(regra, agora):
    tipo = regra["tipo"]
    if tipo in (LOGIN, MANUAL):
        return None
    if tipo == INTERVALO:
        minutos = int(regra["minutos"])
        if minutos < 1:
            raise ValueError("Informe pelo menos um minuto.")
        return agora.replace(microsecond=0) + timedelta(minutes=minutos)
    horario = time.fromisoformat(regra["hora"])
    if tipo == UNICA:
        alvo = datetime.combine(datetime.fromisoformat(regra["data"]).date(), horario)
        return alvo if alvo > agora else None
    alvo = datetime.combine(agora.date(), horario)
    if alvo <= agora:
        alvo += timedelta(days=1)
    for _ in range(63):
        if (
            tipo == DIARIA
            or tipo == UTEIS
            and alvo.weekday() < 5
            or tipo == SEMANAL
            and alvo.weekday() == regra["semana"]
            or tipo == MENSAL
            and alvo.day == regra["dia"]
        ):
            return alvo
        alvo += timedelta(days=1)
    raise ValueError("Confira os dias da agenda.")
