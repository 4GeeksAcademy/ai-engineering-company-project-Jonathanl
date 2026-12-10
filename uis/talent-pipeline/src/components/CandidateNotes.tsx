import { formatCandidateDate } from "@/lib/domain";
import type { CandidateNote } from "@/types/candidate";
import type { FormEvent } from "react";

type CandidateNotesProps = {
  notes: CandidateNote[];
  loading: boolean;
  error: string;
  content: string;
  saving: boolean;
  deletingNoteId: string;
  feedback: string;
  actionError: string;
  onContentChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onDelete: (noteId: string) => void;
  onRetry: () => void;
};

export default function CandidateNotes({
  notes,
  loading,
  error,
  content,
  saving,
  deletingNoteId,
  feedback,
  actionError,
  onContentChange,
  onSubmit,
  onDelete,
  onRetry,
}: CandidateNotesProps) {
  return (
    <section className="panel section-card notes-card">
      <h2 className="section-title">Notas internas <span className="count">({notes.length})</span></h2>
      <form className="note-form" onSubmit={onSubmit}>
        <label className="field-label" htmlFor="new-note">Añadir nota para el equipo</label>
        <textarea id="new-note" className="control note-input" value={content} onChange={(event) => onContentChange(event.target.value)} placeholder="Escribe una nota interna sobre esta candidatura…" rows={3} maxLength={2000} />
        <button className="primary-button" type="submit" disabled={saving || Boolean(deletingNoteId) || !content.trim()}>{saving ? "Guardando…" : "Añadir nota"}</button>
      </form>
      {feedback && <p className="feedback-success" role="status">{feedback}</p>}
      {actionError && <p className="feedback-error" role="alert">{actionError} Vuelve a intentarlo; si el problema continúa, contacta con soporte.</p>}
      {loading ? <p className="state" role="status"><span className="loading-dot" />Cargando notas…</p> : error ? <div className="state error" role="alert"><p>No se pudieron cargar las notas.</p><p>{error}</p><button type="button" className="control" onClick={onRetry}>Volver a intentar</button></div> : notes.length === 0 ? <p className="state">Todavía no hay notas para esta candidatura.</p> : (
        <ul className="notes-list">{notes.map((note) => <li className="note-item" key={note.id}><div><p className="note-content">{note.content}</p><time className="subtle" dateTime={note.created_at}>{formatCandidateDate(note.created_at)}</time></div><button className="delete-button" type="button" disabled={Boolean(deletingNoteId)} onClick={() => onDelete(note.id)} aria-label={`Eliminar nota del ${formatCandidateDate(note.created_at)}`}>{deletingNoteId === note.id ? "Eliminando…" : "Eliminar"}</button></li>)}</ul>
      )}
    </section>
  );
}
