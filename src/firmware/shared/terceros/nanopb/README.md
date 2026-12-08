# nanopb (runtime C)

Runtime de [nanopb](https://github.com/nanopb/nanopb), copiado sin modificaciones del tag `nanopb-0.4.9.3` el 2026-12-01: `pb.h`, `pb_common.*`, `pb_encode.*` y `pb_decode.*`. Codifica y decodifica los mensajes de `../../mensajes/mensajes.proto` sin memoria dinámica (ADR-050).

- **Versión:** tiene que coincidir con la del generador, `nanopb` 0.4.9.3 en el entorno de `contratos` (`../../python/pyproject.toml`). El código generado verifica `PB_PROTO_HEADER_VERSION`.
- **Licencia:** zlib (`LICENSE.txt`), verificada al copiar: permite incluirlo y redistribuirlo, con la condición de conservar el aviso y de marcar cualquier versión modificada.
- **Para actualizar:** copiar los mismos archivos del tag nuevo, subir la versión del generador en el `pyproject.toml` y regenerar con `tools/generar.py`.
