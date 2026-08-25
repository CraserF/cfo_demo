/**
 * §12: "This does not exist yet" is a third thing, distinct from both pass and fail —
 * it must look like a third thing. Used for an act whose metrics/controls haven't
 * landed yet, so the page never renders a blank panel or a fabricated zero.
 */
export function NotYetBuilt({ title, reason }: { title: string; reason: string }) {
  return (
    <div
      className="p-8 text-center"
      style={{
        border: `1px dashed var(--color-rule)`,
        borderRadius: "var(--radius-card)",
        color: "var(--color-ink-subtle)",
      }}
    >
      <p style={{ fontSize: "var(--text-lede)" }}>{title}</p>
      <p className="mt-2 mx-auto" style={{ maxWidth: "48ch" }}>
        {reason}
      </p>
    </div>
  );
}
