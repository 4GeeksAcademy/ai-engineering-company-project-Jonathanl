# Fase 1 — Auditoría

> Consejo: Un buen punto de partida es la autenticación — rutas como registro, login y restauración/restablecimiento de contraseña suelen ser las de mayor riesgo. un objeto ORM de usuario en crudo puede filtrar `hashed_password`, y los handlers de auth a menudo devuelven más de lo que el cliente necesita. Al revisar respuestas de auth, estas comprobaciones suelen detectar problemas rápido:
>
> - Evita devolver contraseñas — en texto plano o hasheadas — en el cuerpo de cualquier respuesta.
> - Valora limitar el email en respuestas de auth — registro, login y restauración de contraseña suelen funcionar mejor cuando devuelven solo lo que el cliente necesita a continuación (por ejemplo, un token, un mensaje genérico de confirmación o una proyección segura del usuario sin campos de credenciales). El email suele ir en el cuerpo de la petición; reenviarlo en la respuesta merece cuestionarse salvo que tu auditoría documente el motivo.
>
> Puedes anotar las rutas de auth al inicio de `docs/serialization-audit.md` antes de seguir con el resto de la API.

- Lista todos los endpoints de tu aplicación FastAPI (ruta, método y propósito).
- Para cada endpoint, documenta su comportamiento de respuesta actual: ¿usa `response_model`? ¿Devuelve un objeto ORM en crudo, un dict o un esquema tipado?
- Clasifica cada endpoint en uno de estos tres estados:
  - ✅ Ya serializado — tiene un `response_model` explícito y el esquema es adecuado.
  - ⚠️ Parcialmente serializado — tiene un `response_model` pero está incompleto, expone campos innecesarios o no coincide con lo que necesita el cliente.
  - ❌ Sin serializar — devuelve un objeto ORM en crudo o un dict sin tipado.
- Registra los resultados de la auditoría en un archivo Markdown en `docs/serialization-audit.md`.

---

# Fase 2 — Implementación

- Crea o actualiza los esquemas Pydantic para cada endpoint clasificado como ❌ o ⚠️.
- Asegúrate de que cada endpoint tiene un `response_model` explícito declarado en su decorador de ruta.
- Para endpoints de listado: define un esquema que devuelva solo los campos que los consumidores necesitan. Evita devolver objetos anidados completos cuando una representación plana es suficiente.
- Para endpoints de escritura (POST, PUT, PATCH): define un esquema de entrada separado que acepte únicamente los campos que deben poder escribirse. No reutilices el esquema de respuesta como esquema de entrada.
- Asegúrate de que ningún endpoint exponga campos sensibles (por ejemplo, contraseñas hasheadas, tokens internos, claves foráneas en bruto cuando hay un objeto anidado disponible). Las rutas de auth (registro, login, forgot/reset password) nunca deben devolver contraseñas ni email en el cuerpo de la respuesta. `GET /auth/me` sí puede devolver el email del propio llamante — la vista del perfil depende de ello.
- Cuando una relación sea necesaria en la respuesta, decide explícitamente: devolver el objeto anidado completo, devolver solo el ID relacionado o devolver una proyección plana — y documenta esa decisión en tu archivo de auditoría.

---

# Fase 3 — Verificación

- Confirma que todos los endpoints siguen pasando los tests existentes tras los cambios de esquema.
- Prueba manualmente al menos tres endpoints usando la documentación interactiva de FastAPI (`/docs`) y verifica que el shape de la respuesta coincide con el esquema definido.
- Actualiza el documento de auditoría para marcar todos los endpoints como ✅ una vez completada la implementación.

---

# ✅ Qué vamos a evaluar

- Cada endpoint de la aplicación tiene un `response_model` explícito declarado.
- Los esquemas Pydantic están definidos tanto para entrada como para salida donde corresponde — los esquemas de entrada y salida no se confunden entre sí.
- Los esquemas de endpoints de listado devuelven solo los campos necesarios para el consumidor — sin anidado innecesario ni over-fetching.
- Ningún endpoint expone contraseñas hasheadas ni tokens internos en su esquema de respuesta. Los flujos de auth no autenticados (registro, login, forgot/reset) no reenvían el email. `GET /auth/me` puede devolver el email del usuario autenticado.
- El documento de auditoría de serialización (`docs/serialization-audit.md`) existe, lista todos los endpoints, su estado original y los cambios aplicados.
- La aplicación sigue funcionando correctamente después de todos los cambios de esquema — sin regresiones.

> Nota: La calidad del documento de auditoría se evalúa como un entregable en sí mismo. Una implementación completa sin registro de auditoría no es suficiente.