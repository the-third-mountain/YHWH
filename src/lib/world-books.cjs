function parseBooks(source) {
  return source.split('\n').flatMap(line => {
    const match = line.match(/^\d+\.\s+(?:\[([^\]]+)\]\((https?:\/\/[^)]+)\)|(.+))$/);
    return match ? [{ title: match[1] || match[3], url: match[2] || null }] : [];
  });
}

module.exports = { parseBooks };
