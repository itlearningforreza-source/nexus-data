import { Link } from 'react-router-dom';

// Truthful public landing. No fabricated testimonials, users, benchmarks, certs.
export default function Landing() {
  return (
    <div className="mx-auto max-w-3xl p-8 text-foreground">
      <header className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight">Nexus Data</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          A local-first, single-user data workspace for importing, understanding, preparing, analyzing,
          visualizing, explaining, exporting and reproducing data.
        </p>
        <div className="mt-4 inline-block rounded-lg border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
          Limited public beta · no SLA · not enterprise · not certified
        </div>
      </header>

      <section className="mb-8">
        <h2 className="mb-2 text-lg font-semibold">Core workflow</h2>
        <p className="text-sm">
          IMPORT → PROFILE → PREPARE → ANALYZE → VISUALIZE → EXPORT → REPRODUCE.
          CSV/TSV/XLSX/XLS/JSON/JSONL/Parquet/Feather; data quality profiling; cleaning; transformation
          pipeline; read-only SQL (DuckDB); charts; descriptive statistics; t-tests; ANOVA; chi-square;
          correlation; OLS regression; time-series; spreadsheet formulas; scikit-learn ML; HTML/PDF
          reports; dataset versioning & restore; saved queries; jobs. 
        </p>
      </section>

      <section className="mb-8">
        <h2 className="mb-2 text-lg font-semibold">Use cases</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li>Students & researchers exploring real datasets</li>
          <li>Economics/statistics/data-science coursework</li>
          <li>Independent analysts & freelancers</li>
          <li>Small teams (single-user projects; no sharing in this beta)</li>
        </ul>
      </section>

      <section className="mb-8">
        <h2 className="mb-2 text-lg font-semibold">Limitations (honest)</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
          <li>Single-worker, local-first; not horizontally scalable; no SLA; no 10M-row guarantee.</li>
          <li>Server-side notebook code execution is <strong>disabled by default</strong>.</li>
          <li>Spreadsheet formula engine is a <strong>subset</strong>, not full Excel.</li>
          <li>Econometrics / quantitative finance are backend services, not public HTTP endpoints.</li>
          <li><strong>No password reset / account deletion / refresh token</strong> in this beta.</li>
          <li>Statistical significance ≠ practical significance; correlation ≠ causation; AI ≠ source of truth.</li>
          <li>No GDPR / ISO / SOC2 / HIPAA certification. See docs/PRIVACY, docs/TERMS, docs/BETA.</li>
        </ul>
      </section>

      <section className="mb-8 flex flex-wrap gap-3">
        <Link to="/auth" className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white">Register / Log in</Link>
        <a href="/api/v1/docs" className="rounded-lg border border-border px-4 py-2 text-sm">API docs</a>
      </section>

      <footer className="text-xs text-muted-foreground">
        Open-source (MIT). Contact & feedback channel is operator-provided; no fabricated contact.
        See <code>docs/</code>. Beta status: <strong>READY FOR LIMITED PUBLIC BETA — deployment pending manual requirements</strong>.
      </footer>
    </div>
  );
}
