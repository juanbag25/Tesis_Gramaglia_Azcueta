"""GENERADO por src/firmware/tools/generar.py: no editar a mano.

UUID del servicio propio de la cintura (ADR-051), desde src/firmware/waist/cintura.gatt.
"""

SERVICIO = "7d990001-0ff9-44fa-b80e-a3cf82c811bf"
STREAM = "7d990002-0ff9-44fa-b80e-a3cf82c811bf"
ZANCADAS = "7d990003-0ff9-44fa-b80e-a3cf82c811bf"
ESTADO = "7d990004-0ff9-44fa-b80e-a3cf82c811bf"
CONTROL = "7d990005-0ff9-44fa-b80e-a3cf82c811bf"
OTA = "7d990006-0ff9-44fa-b80e-a3cf82c811bf"

CARACTERISTICAS = {
    "stream": STREAM,
    "zancadas": ZANCADAS,
    "estado": ESTADO,
    "control": CONTROL,
    "ota": OTA,
}

# Propiedades tal como están en el .gatt.
PROPIEDADES = {
    "stream": "NOTIFY | DYNAMIC | AUTHENTICATION_REQUIRED | ENCRYPTION_KEY_SIZE_16",
    "zancadas": "NOTIFY | DYNAMIC | AUTHENTICATION_REQUIRED | ENCRYPTION_KEY_SIZE_16",
    "estado": "READ | NOTIFY | DYNAMIC | AUTHENTICATION_REQUIRED | ENCRYPTION_KEY_SIZE_16",
    "control": "WRITE | NOTIFY | DYNAMIC | AUTHENTICATION_REQUIRED | ENCRYPTION_KEY_SIZE_16",
    "ota": "WRITE_WITHOUT_RESPONSE | NOTIFY | DYNAMIC | AUTHENTICATION_REQUIRED | ENCRYPTION_KEY_SIZE_16",
}
