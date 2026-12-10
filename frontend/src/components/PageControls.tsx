interface PageControlsProps {
  label: string;
  page: number;
  previous: boolean;
  next: boolean;
  disabled?: boolean;
  onChange: (page: number) => void;
}

export default function PageControls({ label, page, previous, next, disabled, onChange }: PageControlsProps) {
  if (page === 1 && !next) return null;
  return (
    <nav className="list-page-controls" aria-label={label}>
      <button type="button" disabled={disabled || !previous} onClick={() => onChange(page - 1)}>Previous</button>
      <span aria-current="page">Page {page}</span>
      <button type="button" disabled={disabled || !next} onClick={() => onChange(page + 1)}>Next</button>
    </nav>
  );
}
