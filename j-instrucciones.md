# 🖥️ Qué debes hacer

## Medición inicial

> ⚠️ IMPORTANTE: Todas las ejecuciones de Lighthouse (antes y después) deben hacerse contra el servidor de producción (`build + start`). Un informe tomado con `npm run dev` no es válido para este proyecto.

- Ejecuta Lighthouse en el sitio corporativo en modo escritorio y móvil — como mínimo en la página de inicio, más cualquier otra vista que consideres suficientemente compleja para auditar. Registra las cuatro puntuaciones por página y por modo.
- Ejecuta Lighthouse en el backoffice — como mínimo en el dashboard principal o la vista con más elementos. Registra las cuatro puntuaciones por página.
- Toma capturas de pantalla de ambos informes y realiza un commit en la carpeta `/audit/before/` del repositorio.

## Análisis del código

- Revisa ambos frontends e identifica al menos dos casos en los que un componente o bloque de lógica se repita y pueda extraerse en un componente compartido o un Custom Hook.
- Documenta cada caso en `AUDIT.md`: dónde aparece, por qué es candidato a refactorización y cómo quedaría la abstracción compartida.

## Instalación de skills de agente

- En caso de necesitarlo, instala una o más de las skills de agente indicadas por el CTO:
  - `https://www.skills.sh/addyosmani/web-quality-skills/core-web-vitals`
  - `https://www.skills.sh/addyosmani/web-quality-skills/performance`
  - `https://www.skills.sh/cloudflare/skills/web-perf`
- Ejecuta el agente sobre ambos frontends y registra las correcciones que identifica.

## Correcciones

- Prioriza los KPI principales (TTFB, LCP, CLS, INP, puntuación de Performance) antes que auditorías secundarias de Lighthouse; usa el agente para interpretar un indicador cada vez.
- Aplica correcciones de forma incremental — un problema por commit, y vuelve a ejecutar Lighthouse en la misma URL tras cada cambio para confirmar el impacto.
- Aplica las correcciones que las skills de agente clasifiquen como correcciones requeridas (no sugerencias).
- Aplica las refactorizaciones identificadas durante el análisis del código — extrae al menos un componente reutilizable o Custom Hook.

## Medición final

- Vuelve a ejecutar Lighthouse en ambos frontends tras las correcciones.
- Toma nuevas capturas de pantalla y realiza un commit en `/audit/after/`.

## Entregables

- Escribe `AUDIT.md` con: puntuaciones iniciales de Lighthouse, problemas identificados con explicación de causa raíz para cada uno, y el análisis de refactorización.
- Escribe `REPORT.md` con: descripción de cada corrección aplicada, comparativa de puntuaciones antes/después, y tu valoración de qué tuvo mayor impacto.
- Realiza un commit de ambos archivos markdown y todas las capturas de pantalla en el repositorio.

> ⚠️ IMPORTANTE: No reestructures la arquitectura de ninguno de los frontends para pasar esta auditoría. Aplica correcciones dirigidas. El objetivo es la mejora, no una reescritura.

---

# ✅ Qué vamos a evaluar

- Lighthouse se ejecutó en ambos frontends antes y después en modo producción (`build + start`, no `dev`), con capturas de pantalla con commit en el repositorio.
- `AUDIT.md` identifica problemas concretos con razonamiento sobre causa raíz — no solo una lista de lo que Lighthouse marcó.
- Al menos un componente reutilizable o Custom Hook fue extraído e integrado en el codebase.
- `REPORT.md` muestra una mejora medible en al menos una puntuación de Lighthouse por frontend.
- Si se instalaron skills de agente, hay evidencia de su uso en el proceso de corrección.
- Las correcciones aplicadas atacan causas reales (optimización de imágenes, layout shift, problemas de hidratación) y no cambios superficiales que inflan las puntuaciones sin resolver el problema subyacente.
- La calidad del código se mantiene tras la refactorización — sin funcionalidades rotas ni regresiones.

> Nota: Obtener una puntuación de 100 no es un criterio de evaluación. La mejora basada en evidencia y la calidad del análisis sí lo son.