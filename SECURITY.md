# Política de seguridad

Cierra la no conformidad **NC-13** de la auditoría del 04/09/2026, y el control
**A.6.8** del Anexo A de ISO/IEC 27001 (notificación de eventos de seguridad).

## Alcance

Este es un proyecto **académico y personal**, de un solo autor, sin usuarios
terceros. No hay equipo de seguridad, ni acuerdo de nivel de servicio, ni
programa de recompensas. Decirlo primero evita que nadie espere de aquí lo que
esto no puede dar.

Lo que sí hay es un compromiso concreto: **si encuentras un fallo, se mira y se
responde**.

## Cómo reportar

Abre una incidencia en el repositorio:
<https://github.com/Jordiprof/Reto/issues>

Si el fallo es **explotable y no está publicado**, no lo detalles en la
incidencia: escribe una que diga solo que has encontrado algo y por qué canal
prefieres dar el detalle.

Plazo realista de primera respuesta: **una semana**. No es un compromiso
contractual, es lo que una persona sola puede sostener.

## Qué está en alcance

| En alcance | Fuera de alcance |
|---|---|
| El código de `src/` | Los proveedores de LLM (Groq, Gemini, OpenRouter, Ollama) |
| La cadena de dependencias de `requirements-lock.txt` | Telegram como plataforma |
| El CI de `.github/workflows/` | La infraestructura de Hetzner |
| Las unidades systemd de `scripts/` | El navegador o el sistema operativo de quien lo ejecute |

El alcance completo, con sus motivos, está en
[`docs/normas/00_alcance.md`](docs/normas/00_alcance.md).

## Lo que este proyecto NO garantiza

Está declarado sin adornos en [`docs/E4_Entrega_Final.md`](docs/E4_Entrega_Final.md) §1.0,
y se repite aquí porque es lo primero que debería saber quien vaya a usarlo:

- **Seguro frente a terceros: sí.** Lista blanca de `user_id` que falla cerrado,
  solo chat privado, guardián anti-SSRF, validación de argumentos.
- **Privado: a medias, por diseño.** El texto de cada turno **viaja al proveedor
  del LLM**. El cifrado protege el disco, no la conversación.
- **Confidencial: no.** La clave de cifrado vive en la misma carpeta que los
  datos que cifra. Protege contra el descuido, no contra alguien con acceso a la
  máquina.

Reportar cualquiera de esos tres puntos como vulnerabilidad no aporta nada: ya
están declarados como limitaciones aceptadas.

## Vulnerabilidades conocidas y aceptadas

**Aceptadas: ninguna.** El CI no ignora ningún aviso de `pip-audit`.

**Pendiente de parche: `pillow` 13.0.0** (CVE-2026-137940, publicada el 22/12/2026,
gravedad moderada, sin versión corregida a 23/12/2026). Llega a través de
`fastembed`. El fallo está en `ImageMath`, que ni este proyecto ni ninguna de sus
dependencias usa. Hasta que `pillow` publique la corrección, `pip-audit` deja el CI
en rojo.

Hasta el 23/12/2026 se aceptaban cuatro CVE de `chromadb` (CVE-2026-45829, 45830,
45831 y 45833), que exigían su modo servidor y no tenían parche. Se quitó la
librería, y con ella `orjson`, que tenía otros cuatro fallos sin corregir. El
índice de la memoria lo lleva ahora [`src/indice_vectores.py`](src/indice_vectores.py).

## Cómo se verifica la seguridad aquí

No es una promesa: son controles que se ejecutan.

- **`pip-audit` en cada push**, sin `continue-on-error`. Una CVE nueva tumba el
  CI — ha pasado dos veces (14/08 y 06/09) y las dos se arreglaron subiendo la
  librería, no ignorando el aviso.
- **~204 casos de prueba de seguridad**, una cuarta parte de la batería.
- **Validación por mutación** de los controles críticos: se rompen a propósito y
  se comprueba que un test se pone rojo (`RNF-08`).
- **Dependencias fijadas con hash SHA256** (`--require-hashes`): la versión dice
  *qué* paquete quieres, el hash fija su *contenido*.
- **Acciones de GitHub fijadas por SHA**, no por etiqueta.

El detalle control a control está en
[`docs/normas/05_ISO-27001_declaracion_aplicabilidad.md`](docs/normas/05_ISO-27001_declaracion_aplicabilidad.md).
