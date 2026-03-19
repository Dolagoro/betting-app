export function SectionCard({ title, eyebrow, action, children }) {
  return (
    <section className="glass-panel p-5 sm:p-6">
      <div className="flex flex-col gap-4 border-b border-white/10 pb-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          {eyebrow ? <p className="metric-chip">{eyebrow}</p> : null}
          <h2 className="section-title mt-3 text-3xl text-white">{title}</h2>
        </div>
        {action}
      </div>
      <div className="pt-5">{children}</div>
    </section>
  );
}
