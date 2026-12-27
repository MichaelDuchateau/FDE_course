function Inline({ text }: Readonly<{ text: string }>) {
  return text
    .split("**")
    .map((part, index) =>
      index % 2 ? <strong key={index}>{part}</strong> : part,
    );
}

function Block({ text }: Readonly<{ text: string }>) {
  const lines = text.split("\n");
  if (text.startsWith("#")) return <h3>{text.slice(text.indexOf(" ") + 1)}</h3>;

  const items = lines.map((line) => (
    <li key={line}>
      <Inline text={line.slice(line.indexOf(" ") + 1)} />
    </li>
  ));
  if (lines.every((line) => line.startsWith("- "))) return <ul>{items}</ul>;
  if (lines.every((line) => /^\d+\. /.test(line))) return <ol>{items}</ol>;
  return (
    <p>
      <Inline text={text} />
    </p>
  );
}

/** Shows the headings, lists and bold text of our own documents. */
export function Markdown({ text }: Readonly<{ text: string }>) {
  return (
    <div className="markdown">
      {text
        .trim()
        .split(/\n\n+/)
        .map((block) => (
          <Block key={block} text={block} />
        ))}
    </div>
  );
}
