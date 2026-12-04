# 🖥️ Qué debes hacer

## Análisis y optimización del frontend

- Revisa tu aplicación Next.js e identifica al menos dos componentes o rutas que sean buenos candidatos para Lazy Loading. Documenta tu razonamiento: ¿por qué está justificado diferir la carga de este componente?
- Implementa Lazy Loading para esos componentes usando `next/dynamic` o `React.lazy`.
- Revisa tus componentes en busca de valores calculados costosos. Identifica al menos una oportunidad de `useMemo` donde el cálculo sea no trivial y el array de dependencias esté bien definido.
- Implementa la optimización con `useMemo`. No lo apliques a cálculos triviales.

## Análisis y optimización del backend

- Lista todos los endpoints de tu aplicación FastAPI. Para cada uno, evalúa: (a) ¿cuánto cuesta la operación? (b) ¿con qué frecuencia se llama? (c) ¿con qué frecuencia cambian los datos subyacentes?
- Identifica al menos dos endpoints que cumplan los criterios de coste + frecuencia + estabilidad para el caché.
- Implementa el caché para esos endpoints. Puedes usar un diccionario en memoria con lógica de TTL, `functools.lru_cache` donde aplique, o una caché basada en Redis si tu stack lo soporta.
- Implementa la invalidación de caché: si los datos subyacentes cambian (por ejemplo, una operación de escritura), los valores cacheados relevantes deben limpiarse o marcarse como obsoletos.

> ⚠️ IMPORTANTE: No cachees endpoints que devuelvan datos personalizados, de sesión o sensibles sin acotar la clave de caché al usuario autenticado. Una clave de caché compartida para datos privados es una fuga de datos, no una mejora de rendimiento.

## Informe técnico

- Escribe un `CACHING_REPORT.md` (o equivalente) en tu monorepo con las siguientes secciones:
  - **Decisiones en el frontend:** qué componentes se cargaron de forma diferida y por qué; qué valores se memoizaron y cuál es el beneficio medido o estimado.
  - **Decisiones en el backend:** para cada endpoint cacheado, documenta el coste de la operación, la frecuencia estimada de llamadas, el TTL elegido y la estrategia de invalidación.
  - **Intercambios reconocidos:** al menos una discusión explícita sobre el intercambio entre frescura y rendimiento — dónde elegiste un TTL concreto y por qué ese nivel de potencial desactualización es aceptable para este caso de uso.
  - **Qué no se cacheó y por qué:** identifica al menos un endpoint o componente que consideraste pero decidiste no cachear, con justificación.

---

# ✅ Qué vamos a evaluar

- Al menos dos componentes o rutas implementan Lazy Loading con justificación documentada.
- Al menos un `useMemo` se aplica a un valor calculado no trivial con un array de dependencias correcto.
- Al menos dos endpoints del backend están cacheados con expiración basada en TTL.
- La invalidación de caché está implementada: los valores cacheados se limpian cuando cambian los datos subyacentes.
- Ningún dato privado o de sesión se almacena en una clave de caché compartida.
- El `CACHING_REPORT.md` está presente y aborda todas las secciones requeridas.
- Las decisiones del informe son específicas y justificadas — no genéricas ("cacheamos esto porque es lento").
- Al menos un intercambio (frescura vs. rendimiento) se discute explícitamente.

> Nota: La evaluación se centra en la calidad de las decisiones y la corrección de la implementación, no en el número de endpoints o componentes cacheados. Pocas decisiones bien justificadas son preferibles a muchas decisiones sin justificación.