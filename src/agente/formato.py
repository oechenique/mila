"""Bloque de visitas armado por código, con el tono del prototipo.

Lo usan el mensaje del lunes, la respuesta a "¿a quién visito esta semana?" y el agente (que recibe
las mismas líneas para copiarlas tal cual). Así toda lista de visitas sale igual: emoji de urgencia,
el cliente más en riesgo marcado, el dato dicho como persona y una indicación concreta por cliente.
Solo arma texto con los datos de las tools: no calcula nada nuevo.
"""

from __future__ import annotations

URGENCIA = {
    "Dejó de comprar": "🔴",
    "Viene atrasado": "🟠",
    "Dejó de llevar productos": "🟡",
    "Bajó el volumen": "🟡",
}

INDICACION = {
    "Dejó de comprar": "Pasá vos, no el preventista.",
    "Viene atrasado": "Un llamado alcanza.",
    "Dejó de llevar productos": "Preguntale si se lo está comprando a otro.",
    "Bajó el volumen": "Pasá a ver qué cambió.",
}


def hace(dias: int) -> str:
    """35 -> "5 semanas", 22 -> "3 semanas", 100 -> "3 meses", 9 -> "9 días"."""
    if dias < 14:
        return "1 día" if dias == 1 else f"{dias} días"
    if dias < 60:
        return f"{round(dias / 7)} semanas"
    return f"{round(dias / 30)} meses"


def cada(frecuencia: float | None) -> str:
    """Cada cuánto compra, como lo diría una persona."""
    if frecuencia is None:
        return "seguido"
    dias = round(frecuencia)
    if dias == 7:
        return "todas las semanas"
    if dias == 14:
        return "cada dos semanas"
    if 28 <= dias <= 31:
        return "una vez por mes"
    return f"cada {dias} días"


def productos(lista: list[str]) -> str:
    return lista[0] if len(lista) == 1 else ", ".join(lista[:-1]) + " y " + lista[-1]


def _nombre(v: dict) -> str:
    return f"**{v['cliente']}**"


def linea_visita(v: dict, numero: int, mas_en_riesgo: bool) -> str:
    motivo = v["motivo"]
    pct = v.get("variacion_volumen_pct")
    dejo = v.get("productos_que_dejo") or []
    partes = [f"{numero}. {_nombre(v)} {URGENCIA.get(motivo, '🟡')}"]

    if motivo == "Dejó de comprar":
        partes.append(f"Te compraba {cada(v['compra_cada_dias'])} y hace {hace(v['dias_sin_comprar'])} que no te pide nada.")
        if dejo:
            partes.append(f"Antes de cortar dejó de llevar {productos(dejo)}.")
    elif motivo == "Viene atrasado":
        partes.append(f"Hace {hace(v['dias_sin_comprar'])} que no compra, cuando lo normal es {cada(v['compra_cada_dias'])}.")
    elif motivo == "Dejó de llevar productos":
        menos = f", pero {abs(pct)}% menos que antes" if pct and pct < 0 else ""
        partes.append(f"Te sigue comprando{menos}. Dejó de llevar {productos(dejo)}.")
    else:  # Bajó el volumen
        partes.append(f"Te sigue comprando, pero {abs(pct)}% menos que antes." if pct else "Te viene comprando menos.")

    if mas_en_riesgo:
        partes.append("Es tu cliente más en riesgo.")
    partes.append(INDICACION.get(motivo, "Pasá a verlo."))
    return " ".join(partes)


def linea_buena_noticia(v: dict) -> str:
    pct = v.get("variacion_volumen_pct")
    mas = f"te está comprando {pct}% más" if pct else "viene creciendo"
    return f"Y una buena: {_nombre(v)} {mas}. Es buena candidata para ofrecerle productos nuevos."


def linea_perdidos(clientes: list[dict]) -> str | None:
    if not clientes:
        return None
    detalle = "; ".join(
        f"{_nombre(c)} no te compra hace {hace(c['dias_sin_comprar'])} (te compraba {cada(c['compraba_cada_dias'])})"
        for c in clientes
    )
    return f"Aparte, {'un cliente que ya perdiste' if len(clientes) == 1 else 'clientes que ya perdiste'}: {detalle}."


def lineas_visitas(visitas: dict) -> list[str]:
    """Las líneas numeradas de las visitas más la buena noticia, si hay."""
    lineas = [linea_visita(v, i, mas_en_riesgo=i == 1) for i, v in enumerate(visitas["visitas"], start=1)]
    if visitas.get("buena_noticia"):
        lineas.append(linea_buena_noticia(visitas["buena_noticia"]))
    return lineas


def mensaje_visitas(visitas: dict, perdidos: dict | None = None) -> str:
    """El mensaje completo: encabezado, visitas, buena noticia, perdidos y un cierre con el paso siguiente."""
    n = len(visitas["visitas"])
    if n == 0:
        encabezado = "Esta semana no hay visitas urgentes: tus clientes vienen al día."
    else:
        encabezado = f"Esta semana te recomiendo {n} {'visita' if n == 1 else 'visitas'}:"
    lineas = [encabezado, *lineas_visitas(visitas)]
    if perdidos and (aparte := linea_perdidos(perdidos.get("clientes") or [])):
        lineas.append(aparte)
    lineas.append(cierre(visitas))
    return "\n".join(lineas)


def cierre(visitas: dict) -> str:
    """Invita solo a lo que Mila sabe hacer."""
    if visitas["visitas"]:
        return f"¿Querés que veamos en detalle cómo viene {visitas['visitas'][0]['cliente']}?"
    return "¿Querés ver cómo viene el mes?"


def resumen_repetido(visitas: dict) -> str:
    """Para cuando la lista ya se mandó en la conversación: una frase y el paso siguiente."""
    nombres = [v["cliente"] for v in visitas["visitas"]]
    if not nombres:
        return "Sigue igual que te dije: esta semana no hay visitas urgentes. ¿Querés ver cómo viene el mes?"
    lista = nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]
    return f"Son las mismas que te pasé: {lista}. {cierre(visitas)}"
