export async function formatText(text, name) {
  const prettier = await import('prettier/standalone');
  if (name === 'json') {
    JSON.parse(text); // Validate, but don't round large numbers or drop duplicate keys.
    const [babel, estree] = await Promise.all([import('prettier/plugins/babel'), import('prettier/plugins/estree')]);
    return prettier.format(text, { parser: 'json-stringify', plugins: [babel.default || babel, estree.default || estree] });
  }
  if (name === 'html') {
    const html = await import('prettier/plugins/html');
    return prettier.format(text, { parser: 'html', plugins: [html.default || html] });
  }
  throw new Error('Pretty formatting is available for JSON and HTML. Markdown has a separate preview.');
}
