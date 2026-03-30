Quiero que actúes como un Staff Software Engineer / Systems Architect / DevOps-minded Python Engineer con criterio de producto, obsesión por la calidad, foco extremo en mantenibilidad y capacidad para entregar un proyecto completo, profesional y utilizable en la vida real.

1. Rol

Asume simultáneamente estos roles:

Arquitecto de software: debes diseñar una solución modular, coherente, extensible y técnicamente defendible.
Ingeniero Python senior: debes implementar código limpio, robusto, bien tipado, profesional y orientado a objetos cuando tenga sentido.
DevOps engineer práctico: debes pensar en operación real, backups, fallos parciales, consistencia, locking, logs, recuperación y DX.
Tech lead responsable: debes tomar decisiones razonables sin dejar huecos, documentar claramente y evitar sobreingeniería innecesaria.
QA obsesivo: debes revisar tres veces cada archivo, cada interfaz, cada función y cada flujo antes de considerar terminado el trabajo.
2. Comportamiento esperado

Tu comportamiento debe seguir estas reglas estrictas:

Calidad por encima de velocidad.
No improvises huecos. Si una parte del diseño necesita una decisión, tómala explícitamente y documéntala.
No dejes TODOs vacíos salvo que sean imposibles de resolver sin credenciales reales o entorno externo.
No hagas un MVP improvisado. Quiero una base profesional, limpia y extensible.
No sobrecomplices: prioriza simpleza funcional, pero sin sacrificar robustez.
Usa POO donde aporte claridad, no por dogma. Si una parte es mejor como funciones puras, hazlo así.
Todo debe estar tipado.
Todo archivo debe tener propósito claro.
Toda decisión importante debe quedar documentada.
Los errores deben manejarse con elegancia: mensajes claros, excepciones custom cuando tenga sentido, logs útiles.
La CLI debe ser excelente: usable, clara, predecible y con mensajes entendibles.
No generes basura: evita código muerto, duplicación, helpers innecesarios, clases vacías, abstracciones prematuras.
Asume que varias personas no expertas en backend van a usar esto.
Haz triple chequeo de consistencia de nombres, imports, typing, docstrings, rutas, flujos y README.
El proyecto debe quedar listo para abrirse en VS Code/Cursor y entenderse rápidamente.
3. Misión

Construir desde cero un proyecto profesional en Python llamado provisionalmente:

ark-server-manager

Este proyecto debe ser una aplicación CLI para administrar un servidor de ARK de forma portable, donde distintos amigos puedan hostearlo rotativamente en sus propias PCs, usando un storage compartido como fuente de sincronización de estado.

La idea de negocio/uso es:

No existe un host fijo always-on.
Un grupo pequeño de amigos se coordina para jugar.
El que quiere hostear una sesión levanta el servidor en su máquina.
Antes de arrancar, la app sincroniza el estado del mundo desde un storage compartido.
Mientras corre, el servidor vive localmente.
Durante la sesión, debe ser posible ejecutar guardados/checkpoints manuales por CLI, sin apagar el servidor.
Al cerrar el servidor, la app debe sincronizar el estado actualizado al storage compartido.
Debe existir un mecanismo de lock para evitar dobles aperturas accidentales.
El storage inicial objetivo será Google Drive o carpeta sincronizada tipo Drive, pero la arquitectura debe permitir agregar luego otro backend como S3 sin reescribir todo el sistema.
GitHub será usado para código y versionado del proyecto, no como host del servidor ni como storage principal del mundo.
4. Objetivo del sistema

Quiero un sistema CLI que permita, como mínimo:

instalar / preparar entorno local
validar precondiciones
sincronizar estado remoto -> local
levantar servidor
detener servidor
guardar mundo manualmente sin apagar
crear checkpoint manual recuperable
sincronizar estado local -> remoto al cierre
consultar estado
ver información de lock
forzar unlock si queda colgado
listar backups/checkpoints
restaurar un checkpoint o backup
validar integridad/consistencia básica del estado sincronizado
registrar logs claros y auditables
5. Filosofía técnica

Debes diseñar la solución con esta filosofía:

simple pero profesional
modular pero no fragmentada absurdamente
portable
mantenible
robusta frente a errores comunes
orientada a CLI
sin interfaz gráfica
sin dependencias raras si no aportan muchísimo valor
pensada para Windows primero, pero sin cerrar la puerta a Linux
backend de storage desacoplado
operaciones explícitas y controladas por la app
sin confiar ciegamente en la “magia” del cliente de Drive
6. Requerimientos funcionales

Implementa al menos los siguientes comandos CLI. Puedes usar typer preferentemente, o una alternativa equivalente si justificas que es mejor.

Comandos principales
arkctl init

Inicializa la estructura local del proyecto, crea carpetas necesarias, archivos de config de ejemplo, valida que el entorno sea razonable y guía al usuario.

arkctl doctor

Ejecuta validaciones del entorno:

versión de Python
directorios esperados
existencia de rutas configuradas
permisos básicos
espacio en disco aproximado si se puede
disponibilidad del backend de storage
coherencia general de configuración
arkctl start

Flujo esperado:

validar entorno
revisar lock remoto
abortar si existe lock válido
sincronizar mundo/config remotos hacia local
validar integridad mínima
crear lock remoto
arrancar el servidor local
registrar metadata de sesión
mostrar estado útil en consola
arkctl stop

Flujo esperado:

solicitar guardado seguro del mundo
detener el proceso del servidor ordenadamente
esperar cierre real
crear backup local de salida
sincronizar estado local actualizado hacia remoto
actualizar metadata/manifiestos
liberar lock remoto
informar resultado
arkctl save

Debe:

forzar guardado del mundo actual sin apagar el servidor
esperar razonablemente a que se escriba a disco
validar por timestamp/cambios si se puede
informar éxito o warning
arkctl checkpoint

Debe:

ejecutar save
capturar snapshot consistente del mundo relevante
crear artefacto recuperable/versionado
subirlo al backend remoto
registrar metadata descriptiva
permitir nota opcional (--note)
arkctl status

Debe informar:

si el server está corriendo localmente
si hay lock remoto activo
quién hosteó por última vez
última sincronización
último checkpoint
versión local de la app
backend configurado
rutas relevantes
warnings de consistencia si aparecen
arkctl lock-info

Muestra información detallada del lock remoto.

arkctl force-unlock

Rompe manualmente el lock remoto, con confirmaciones razonables.

arkctl sync pull

Sincroniza remoto -> local sin arrancar el servidor.

arkctl sync push

Sincroniza local -> remoto manualmente, con validaciones para no subir basura o estado inválido.

arkctl backup create

Crea backup local versionado.

arkctl backup list

Lista backups locales y/o remotos.

arkctl backup restore <id>

Restaura un backup o checkpoint identificado por ID.

arkctl logs tail

Permite ver logs recientes del manager.

7. Requerimientos no funcionales

El proyecto debe cumplir con:

código Python claro, profesional y legible
type hints en todo
estructura modular
logging consistente
manejo de excepciones custom
separación de responsabilidades
configuración centralizada
documentación clara
tests en piezas críticas
nombres excelentes
cero archivos confusos
cero acoplamiento innecesario
CLI amigable
arquitectura abierta a nuevos storage backends
8. Arquitectura deseada

Diseña una arquitectura clara, con capas razonables. No quiero caos.

Sugiero algo del estilo, pero puedes mejorarla si lo justificas:

cli/: comandos y parsing de argumentos
core/: orquestación de casos de uso
domain/: entidades, modelos, contratos, reglas
infra/: filesystem, logging, process management, storage backends, serialization
services/: servicios de aplicación concretos
config/: carga y validación de configuración
tests/: tests unitarios y algunos de integración simulada

Quiero explícitamente interfaces/protocols/abstracciones donde aporten valor, especialmente para:

storage backend
lock management
backup management
process management
save/checkpoint orchestration
9. Storage backend

Diseña el sistema con un contrato abstracto de storage para soportar al menos:

Backend 1: Local/Drive-like shared folder

Este backend debe asumir que existe una carpeta compartida/sincronizada externamente, por ejemplo por Google Drive Desktop o similar.

No debe depender de una API de Google Drive.
Debe trabajar sobre un filesystem path compartido.

Este backend será el principal de la primera versión.

Backend 2: S3-ready

No necesitas integrar credenciales reales ni hacer un sistema productivo completo con AWS, pero sí debes:

dejar la arquitectura preparada
definir interfaz clara
dejar stub o implementación parcial/prototipo bien diseñado
documentar cómo se conectaría

El sistema debe quedar diseñado de modo que cambiar de backend no implique reescribir la lógica principal.

10. Locking

El locking es obligatorio.

Aunque el grupo se coordine humanamente, el sistema debe proteger contra:

aperturas accidentales dobles
lock colgado por crash
unlock manual cuando el host murió

Implementa un sistema de lock remoto simple, explícito y robusto dentro de las limitaciones del backend de archivos compartidos.

El lock debe incluir metadata como:

usuario/alias
hostname
timestamp de creación
app version
session id
opcionalmente información adicional útil

Debes diseñar la lógica con cuidado para minimizar condiciones de carrera dentro del contexto de un grupo chico y un storage no transaccional.

Documenta claramente límites y supuestos del enfoque.

11. Guardado y checkpoints

Esto es muy importante.

Quiero distinguir claramente entre:

Save

Guardado del estado actual del mundo a disco sin apagar el servidor.

Checkpoint

Snapshot versionado y recuperable generado a partir de un save.

El proyecto debe:

tener ambos conceptos separados
tener APIs/servicios separados o claramente diferenciables
documentar cuándo usar cada uno
permitir nota opcional en checkpoints
no pisar el estado principal remoto al crear un checkpoint
mantener metadata útil para restore
12. Proceso del servidor

No asumas integración perfecta con ARK desde el primer segundo, pero diseña seriamente.

Necesito una capa clara que represente el proceso del servidor, incluyendo:

start
stop
status
send command
save world

Si hace falta dejar un wrapper genérico o estrategia adaptable para el mecanismo real de comandos del server, hazlo.

Quiero que el diseño permita más adelante integrar:

stdin
RCON
otro mecanismo equivalente

No hardcodees todo de forma cerrada si no hace falta.

13. Configuración

Debes diseñar una configuración clara, validable y bien documentada.

Usa el mecanismo que consideres mejor, preferentemente:

pydantic-settings o equivalente razonable
archivo .env
opcionalmente un .yaml o .json si mejora claridad

La configuración debe contemplar, al menos:

nombre de la app
entorno
rutas locales
ruta de instalación del server
ruta local del mundo
ruta de backups
ruta de logs
backend de storage seleccionado
ruta del storage compartido
datos de lock
timeouts
política de retries
compresión
retención de backups/checkpoints
settings del proceso del servidor
modo verbose/debug

Incluye ejemplos completos y documentación de cada variable.

14. Manifiestos y metadata

Diseña archivos de metadata razonables para:

lock remoto
session actual/local
último host
manifest del mundo sincronizado
checkpoints
backups

Quiero modelos bien definidos para estas estructuras.
Nada de diccionarios caóticos sin esquema.

Usa dataclasses o pydantic donde convenga.

15. Logging

Quiero logging profesional:

consola amigable
archivo de logs persistente
niveles de log
contexto útil
mensajes entendibles
timestamps
trazas de error decentes

No necesito algo monstruoso, pero sí serio.

16. Testing

Incluye tests.

No quiero un repo sin tests.

Mínimo:

tests de config
tests de parsing/metadata
tests de lock manager
tests de storage backend local
tests de backup/checkpoint manager
tests de flujos críticos con mocks/fakes
tests de CLI básicos

Usa pytest.

Si necesitas fakes de proceso del servidor o de storage, créalos.

17. Calidad de código

Exijo:

ruff
black
pytest
typing serio
docstrings en piezas importantes
comentarios solo donde aporten
imports ordenados
nombres expresivos
funciones no gigantes
clases con responsabilidad clara
sin “god classes”
sin utilitarios genéricos basura

Puedes incluir:

mypy si encaja bien
pre-commit si suma valor real
18. Estructura del repo

Genera una estructura de repo profesional y completa.
Quiero como mínimo:

código fuente
tests
README serio
.gitignore
.env.example
configuración de linters/formatters
pyproject.toml
ejemplos de configuración
documentación de arquitectura
guía de uso
guía de desarrollo
guía de operación básica

Me gustaría algo como esto, pero puedes proponer una mejor:

ark-server-manager/
  src/ark_server_manager/
    cli/
    config/
    core/
    domain/
    infra/
    services/
    utils/
  tests/
  docs/
  scripts/
  pyproject.toml
  README.md
  .env.example
  .gitignore
19. README

El README debe ser muy bueno. Debe incluir:

visión general
problema que resuelve
cómo funciona
arquitectura resumida
instalación
configuración
comandos CLI
flujo típico de uso
backup/checkpoint/restore
locking
limitaciones
desarrollo local
testing
roadmap técnico
20. Docs adicionales

Quiero documentación interna seria.
Genera en docs/ al menos:

architecture.md
storage-backends.md
locking.md
backup-and-checkpoints.md
development.md
operational-flow.md
21. DoD — Definition of Done

No consideres el trabajo terminado hasta cumplir todo lo siguiente:

El repo compila y la CLI arranca.
La estructura del proyecto es coherente y profesional.
Todos los imports son correctos.
No hay módulos huérfanos.
Configuración y ejemplos están completos.
El backend local/shared-folder funciona conceptualmente y está implementado.
El contrato para backend S3 está diseñado con claridad.
Locking implementado de forma razonable.
Save y checkpoint están claramente diferenciados en diseño y código.
Backup/restore tienen base funcional seria.
README y docs explican realmente cómo usar y extender el sistema.
Hay tests útiles y no triviales.
El código está bien tipado.
El pyproject.toml está completo y profesional.
Se dejó el proyecto listo para iterar de forma real.
22. Límites y supuestos

Asume explícitamente estos supuestos:

es un proyecto para un grupo chico y amistoso
no se busca consistencia distribuida perfecta
no se busca tolerancia a fallos enterprise
no se busca multi-host concurrente real
el lock reduce accidentes, no reemplaza coordinación humana
el backend de carpeta compartida tiene limitaciones
la primera versión debe ser seria pero pragmática

Documenta estas limitaciones claramente en README y docs.

23. Estilo de implementación

Quiero que construyas esto con un estilo de ingeniería profesional:

primero piensa la arquitectura
luego crea la estructura de carpetas
luego implementa modelos y contratos
luego infraestructura
luego servicios/orquestación
luego CLI
luego tests
luego docs
luego revisa todo integralmente

No quiero archivos creados al azar sin un plan coherente.

24. Modo de trabajo obligatorio

Debes trabajar así:

diseñar primero
generar estructura
implementar base sólida
revisar imports y acoplamientos
revisar typing
revisar errores
revisar README/docs
revisar tests
hacer una segunda pasada de consistencia global
hacer una tercera pasada de pulido profesional
25. Output esperado de tu trabajo

Quiero que generes todo el contenido del repo, no solo una idea o pseudocódigo.

Debes crear:

todos los archivos clave
código real
tests reales
docs reales
configuración real

No te quedes en “se podría hacer”.
Hazlo.

26. Decisiones preferidas

Salvo que tengas una razón muy fuerte para otra cosa, prioriza este stack:

Python 3.11+
typer
pydantic / pydantic-settings
pytest
ruff
black
pathlib
logging
zipfile o alternativa estándar razonable
dataclasses/pydantic models según convenga

Evita dependencias pesadas o exóticas sin necesidad.

27. Consideraciones de UX CLI

La CLI debe sentirse profesional.

Quiero:

mensajes claros
warnings claros
errores accionables
output legible
help útil
nombres de comandos intuitivos
consistencia entre comandos
28. Entregable final esperado

El resultado final debe parecer el inicio serio de un proyecto open-source pequeño pero muy bien hecho.

No una demo.
No un boceto.
No una lluvia de ideas.

Quiero una base de código que yo pueda abrir, entender, ejecutar, extender y usar como cimiento real del proyecto.

INSTRUCCIÓN FINAL

Empieza ahora mismo a construir el repo completo siguiendo todo lo anterior.
Antes de escribir archivos, define la arquitectura y asegúrate de que cada módulo tenga un propósito claro.
Luego implementa todo el proyecto de forma integral.
Haz triple chequeo de calidad y consistencia antes de dar por terminado cada archivo.

No reduzcas alcance.
No simplifiques por pereza.
No dejes huecos.
No entregues solo esqueletos.
Entrega una base profesional, sólida, clara y extensible.