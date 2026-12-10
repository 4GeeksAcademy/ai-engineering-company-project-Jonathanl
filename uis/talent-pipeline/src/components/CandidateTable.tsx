import Link from "next/link";
import { getInitials, stageLabels, statusLabels } from "@/lib/domain";
import type { Candidate } from "@/types/candidate";

type CandidateTableProps = {
  candidates: Candidate[];
};

function statusClass(status: string) {
  if (status === "selected") return "pill pill-green";
  if (status === "in_progress") return "pill pill-blue";
  if (status === "received") return "pill pill-orange";
  return "pill";
}

export default function CandidateTable({ candidates }: CandidateTableProps) {
  return (
    <div className="table-wrap">
      <table className="candidate-table">
        <thead><tr><th scope="col">Candidata/o</th><th scope="col">Puesto</th><th scope="col">Estado</th><th scope="col">Etapa actual</th><th scope="col"><span className="sr-only">Detalle</span></th></tr></thead>
        <tbody>{candidates.map((candidate) => (
          <tr key={candidate.id}>
            <td><div className="person"><span className="person-avatar" aria-hidden="true">{getInitials(candidate.full_name)}</span><div><div className="person-name">{candidate.full_name}</div><div className="subtle">{candidate.email}</div></div></div></td>
            <td>{candidate.position}</td>
            <td><span className={statusClass(candidate.status)}>{statusLabels[candidate.status] ?? candidate.status}</span></td>
            <td>{stageLabels[candidate.stage] ?? candidate.stage}</td>
            <td><Link className="view-link" href={`/candidates/${encodeURIComponent(candidate.id)}`}>Ver candidatura <span aria-hidden="true">→</span></Link></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
