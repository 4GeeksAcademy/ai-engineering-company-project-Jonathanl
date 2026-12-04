La plataforma de tu empresa está creciendo. Lo que antes gestionaba un puñado de peticiones al día ahora soporta carga real: más usuarios, más llamadas a la API, interacciones de UI más complejas. El tech lead ha detectado un patrón recurrente en la telemetría: algunos endpoints reciben decenas de peticiones por minuto con consultas idénticas, y algunos componentes se están re-renderizando mucho más de lo necesario.

El encargo es claro: antes del próximo sprint de funcionalidades, el equipo debe analizar la aplicación existente, identificar las oportunidades de caching con mayor impacto y aplicarlas. No se trata de cachear todo — sino de tomar decisiones deliberadas y justificadas sobre qué cachear, dónde hacerlo y durante cuánto tiempo.

Trabajarás directamente sobre el monorepo de tu proyecto transversal. El resultado no es solo código funcional: es un informe técnico estructurado que explica tu razonamiento. Las decisiones de ingeniería sin documentación son solo intuiciones — el equipo necesita entender por qué se tomó cada decisión.

🧠 Conocimiento complementario
¿Cuándo aplicar caching? No todos los datos merecen una caché. Antes de implementar nada, evalúa dos ejes:

Costo de cálculo vs. costo de almacenamiento: ¿es más caro recalcular o volver a consultar ese dato que almacenar una copia? Si una query tarda 400ms y se ejecuta 200 veces por minuto, el caching casi siempre está justificado. Si tarda 2ms y los datos cambian cada 10 segundos, probablemente no.
Frescura de datos vs. rendimiento: un dato cacheado es, por definición, potencialmente desactualizado. Un listado de productos puede tolerar un TTL de 60 segundos. Un saldo bancario no. Cada decisión de caching es un intercambio entre velocidad y consistencia — documéntalo explícitamente.
Caching en el frontend En el frontend, dos técnicas aplican directamente:

Lazy Loading: diferir la carga de componentes o datos hasta que realmente se necesiten. Reduce el tamaño inicial del bundle y el tiempo hasta la interactividad. Útil para componentes pesados que aparecen fuera del viewport inicial o solo en ciertos flujos.
useMemo: memoizar valores calculados costosos dentro de un componente para que solo se recalculen cuando cambian sus dependencias. Aplícalo solo cuando el perfilado muestra que el cálculo es genuinamente costoso — la memoización prematura añade complejidad sin beneficio.
Niveles de caching en el backend En el backend con FastAPI, el enfoque más práctico en esta etapa es una caché en proceso (un diccionario o decorador en memoria) o una caché externa como Redis. La pregunta clave por endpoint es: ¿esta respuesta depende de datos que cambian frecuentemente, y el cálculo implica un coste real? Los endpoints que agregan muchas filas, llaman a servicios externos o aplican filtros complejos son los mejores candidatos.

Disciplina con el TTL Todo valor cacheado debe tener una expiración. Sin TTL, los datos obsoletos viven para siempre. Elige los TTL según la frecuencia con que cambian los datos subyacentes, no por comodidad.

Cómo identificar candidatos con evidencia (no por intuición) Antes de cachear, necesitas datos. En el backend, la forma más rápida de ver qué endpoints merecen atención es medir el tiempo de cada petición.

1. Middleware de timing (sin dependencias)

### Añade esto a tu `main.py`:

```python
import time
import logging
from fastapi import Request

logger = logging.getLogger("api.timing")

@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = (time.perf_counter() - start) * 1000  # ms

    logger.info(
        f"{request.method} {request.url.path} → {response.status_code} | {duration:.1f}ms"
    )
    return response
```

Obtienes una línea de log por petición:

```text
GET /users → 200 | 312.4ms
POST /orders → 201 | 48.2ms
GET /products → 200 | 891.7ms  ← 🐢
```

## ¿Qué buscar en los logs?

| Señal en el log | Pregunta que responde | ¿Candidato a caché? |
|----------------|----------------------|---------------------|
| Latencia alta (>100–200 ms de forma consistente) | ¿Cuánto cuesta la operación? (eje coste) | Sí, si se repite |
| Misma ruta muchas veces en poco tiempo | ¿Con qué frecuencia se llama? (eje frecuencia) | Sí, si la respuesta es la misma |
| Mismo path + mismo status + tiempos similares en lecturas | ¿Los datos subyacentes cambian poco? (eje estabilidad) | Sí, con TTL acorde |

Un endpoint que aparece lento y se invoca en ráfagas con los mismos parámetros (p. ej. GET /products?category=electronics) es un candidato fuerte. Un POST que escribe datos o un GET con respuesta distinta por usuario no lo es — o solo con clave de caché acotada al usuario.

Complementa con tráfico real:

Navega tu frontend o lanza peticiones repetidas (misma URL, mismos query params).
Ordena mentalmente los logs: los paths con más líneas y mayor ms van primero en tu lista de candidatos.
Cruza con el checklist del informe: documenta en CACHING_REPORT.md el tiempo medido antes de cachear y el estimado después.
😉 Carga realista en la base de datos:

Con pocos registros, casi todo el API responde rápido y los logs de timing no revelan dónde el caching aporta valor. Antes de fiarte del middleware, aumenta el volumen en las tablas que alimentan tus lecturas más pesadas (catálogo, pedidos, usuarios con relaciones, etc.).

- has un seeder (script de tu stack: Alembic, seed de Prisma, comando de gestión en Django, etc.) o un script SQL que inserte muchos registros; revísalo y ejecútalo en local.
- Prioriza la calidad de los datos, no solo la cantidad: nombres, categorías, fechas, precios y claves foráneas variadas y coherentes para que filtros, joins, ordenaciones y agregaciones cuesten trabajo de verdad — no quinientas filas idénticas "test".
- Vuelve a ejecutar el middleware de timing tras el seed. En CACHING_REPORT.md, indica volumen aproximado de filas antes y después y cómo cambió la latencia en los endpoints elegidos.
En el frontend:

React DevTools → Profiler: componentes que se re-renderizan sin cambio real de props son candidatos a useMemo o a dividir estado.
Lazy Loading: rutas o modales que no se usan en la carga inicial pero pesan en el bundle (pestaña Network: JS grande que solo se pide al entrar en esa vista).
⚠️ No implementes caché en todo lo lento: primero mide, luego prioriza los casos donde coste × frecuencia × estabilidad justifican el intercambio frescura/rendimiento.

🔀 PR aprobado → haz merge a main. Si no, la funcionalidad no se despliega y tu siguiente rama parte de código desactualizado, lo que acaba en conflictos de merge.