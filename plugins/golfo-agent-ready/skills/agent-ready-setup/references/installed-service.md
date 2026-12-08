# Vender el servicio instalado

Cómo ofrecerle Agent Ready a un profesional que no programa (un estudio jurídico o contable, una
inmobiliaria, un consultorio) y cómo entregárselo. Leer cuando el usuario quiere vender Agent Ready,
pregunta la diferencia entre vender la herramienta y vender el servicio, o prepara una llamada, una
propuesta o una instalación para un cliente.

## Contenido

1. La herramienta y el servicio instalado
2. La oferta
3. Cómo se vende, paso a paso
4. Qué decir claro antes de cobrar
5. El lado técnico de cada paso

## 1. La herramienta y el servicio instalado

Es como un aire acondicionado. Se puede vender la caja, y que cada uno vea cómo lo instala, o se puede
vender «el viernes tu oficina está fresca». El equipo es el mismo; lo que compra el cliente, no.

| | Vender la herramienta | Vender el servicio instalado |
|---|---|---|
| Qué le decís | «Agent Ready configura tu agente de IA» | «En dos semanas te dejo funcionando, con IA y a tu manera, el trabajo que más horas te lleva» |
| Qué recibe | un programa y su documentación | un trabajo suyo que ya sale con IA, con su formato y sus criterios |
| Quién instala y configura | el cliente | vos |
| Qué tiene que aprender | repositorios, configuración, packs | a pedir el trabajo y a revisarlo |
| Por qué paga | por el acceso al programa | por las horas que recupera y por tenerte cerca |

A un profesional que no programa se le vende el servicio. Agent Ready es el motor con el que trabajás vos:
no hace falta nombrarlo en la venta.

## 2. La oferta

> En dos semanas te dejo funcionando, con IA y a tu manera, el trabajo que más horas te lleva.

- **Un solo trabajo,** elegido por el cliente: uno que repite, que le lleva horas y que tiene ejemplos ya
  hechos. Por ejemplo, redactar un acta o preparar un cierre mensual.
- **«A tu manera»** es lo que lo separa de usar un chat de IA suelto: sale con sus formatos y sus criterios, y
  aprende de cada corrección.
- **Un plazo corto y un resultado que se ve.** Lo demás que quiera automatizar es otro trabajo.

## 3. Cómo se vende, paso a paso

1. **Primer mensaje: interesarse, sin ofrecer.** Escribirle a la persona, no a una lista: de dónde se
   conocen y una pregunta concreta sobre su trabajo. Antes de contar qué hacés, entender qué le lleva
   tiempo y por qué. Si responde con un problema real, proponer la llamada.
2. **Llamada gratis de 20 minutos.** Pedirle que muestre cómo hace hoy ese trabajo, de punta a punta.
   Anotar cuánto tarda, cuántas veces por mes lo hace y qué corrige siempre. Si el trabajo no se repite o no
   hay ejemplos, decirlo: no es un buen primer trabajo.
3. **Propuesta corta, por el mismo chat.** Qué trabajo, qué va a poder hacer al final, las dos semanas, el
   precio y la forma de pago: la mitad al empezar y la otra mitad cuando lo esté usando.

   > Por lo que me mostraste, lo que más te lleva es **[trabajo]**: unas **[horas]** por **[semana o mes]**.
   > En dos semanas te lo dejo funcionando con IA, con tu formato. Vos revisás y firmás, como siempre. Sale
   > **[precio]**: la mitad al empezar y la otra mitad cuando lo estés usando. La suscripción a la IA va aparte,
   > a tu nombre. ¿Arrancamos el **[día]**?

4. **Preparación.** Pedirle entre cinco y diez ejemplos ya terminados, **sin datos de sus clientes** (nombres,
   documentos, domicilios y montos reemplazados), y lo que corrige siempre. Con eso se arma su forma de
   trabajo y se prueba antes de instalar.
5. **Instalación por videollamada.** Instalar en su computadora y hacer juntos un trabajo real, pedido por él
   o por ella. Termina cuando le salió, no cuando quedó instalado.
6. **Dos semanas de ajustes.** La persona lo usa y cuenta qué tuvo que corregir; cada corrección queda
   aprendida. Al final se mide otra vez cuánto tarda y se compara con lo anotado en la llamada.
7. **Abono mensual, si quiere seguir.** El cliente paga por mes y recibe soporte, ajustes y trabajos nuevos.
   Dejar escrito cuánto incluye. Si no lo toma, lo instalado sigue siendo suyo y sigue funcionando mientras
   mantenga su suscripción a la IA.

**El primer cliente** puede ser gratis o barato, a cambio de una opinión sincera y, solo si le sirvió, de un
testimonio. Los números de antes y después son los que venden el siguiente: usar los medidos y nunca
prometer un ahorro que no se midió.

## 4. Qué decir claro antes de cobrar

- **La suscripción a la IA la paga el cliente,** aparte y a su nombre. Así la cuenta y sus datos son suyos.
- **El profesional siempre revisa y firma.** La IA prepara el trabajo y se puede equivocar; la responsabilidad
  no cambia de manos.
- **Adónde van los datos.** Lo que la IA lee se procesa en el servicio del proveedor. Con la sincronización
  de equipo, los documentos también quedan en el servicio que aloja el repositorio, siempre privado
  ([team-sync.md](team-sync.md#repositorio-privado)). Que el cliente lo acepte por escrito antes de usar
  documentos reales y confirme que su secreto profesional se lo permite.
- **Aprender entre clientes es con permiso.** `learning.share` viene encendido: lo aprendido en su repositorio,
  nunca sus citas ni sus documentos, entra en el `harvest` de quien lo tenga clonado
  ([learning-share.md](learning-share.md)). Sin un sí explícito, apagarlo.

## 5. El lado técnico de cada paso

| Paso | Qué hacer |
|---|---|
| Preparación | Un repositorio privado por cliente. Su forma de trabajo va en un pack propio, también privado ([profile-packs.md](profile-packs.md)); `assets/examples/estudio-juridico-pack/` y `assets/examples/estudio-contable-pack/` son ejemplos para partir, no packs terminados de un rubro. |
| Requisitos de su computadora | Git, Bash (en Windows viene con Git), Python 3.13 o más nuevo, Claude Code con el comando `claude` en el `PATH` (lo usan los hooks, y `doctor` lo exige) y la app de escritorio de Claude, donde trabaja el cliente, con su suscripción. La app sola no alcanza. Node solo hace falta para el launcher de npm. |
| Instalación | Instalar el plugin, aplicar el stack o los profiles de su pack con las capabilities `learning` y `documents`, y correr `agent-ready doctor` hasta que no falte nada. |
| Sin permiso para compartir lo aprendido | `agent-ready config set learning.share false` |
| Varias personas | Cada una con su identidad ([collaboration.md](collaboration.md)) y el repositorio privado del paso de preparación. |
| Ajustes | Las correcciones se registran solas ([learning.md](learning.md)); `agent-ready learn status` muestra qué aprendió. |
| Entrega | `agent-ready preset delivered` y `agent-ready apply`, para que nada cambie hasta que alguien lo decida ([stable-delivery.md](stable-delivery.md)). |
| Abono | Actualizar con `agent-ready update <fuente> --dry-run` primero, y sumar cada trabajo nuevo a su pack. |

Precios, contactos, propuestas y documentos de un cliente van en su repositorio privado, nunca en un
repositorio público.
