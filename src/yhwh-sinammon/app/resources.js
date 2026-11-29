import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Soup from 'gi://Soup?version=3.0';
import WebKit from 'gi://WebKit2?version=4.1';

export const origin = 'sinammon://app';
export const page = origin + '/index.html';
const mimeTypes = {
  html: 'text/html', css: 'text/css', js: 'text/javascript', mjs: 'text/javascript', json: 'application/json',
  svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg', ttf: 'font/ttf', woff2: 'font/woff2', wasm: 'application/wasm',
};

export function byteRange(header, size) {
  if (!header) return null;
  const match = /^bytes=(\d*)-(\d*)$/.exec(header);
  if (!match || (!match[1] && !match[2]) || size === 0) return false;
  const end = size - 1;
  const first = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]));
  const last = match[1] && match[2] ? Math.min(end, Number(match[2])) : end;
  return first <= last ? { first, last } : false;
}

function respond(request, { stream = Gio.MemoryInputStream.new(), length = 0, mime = 'text/plain', status, headers = {} }) {
  const response = WebKit.URISchemeResponse.new(stream, length);
  response.set_content_type(mime);
  response.set_status(status, null);
  const values = Soup.MessageHeaders.new(Soup.MessageHeadersType.RESPONSE);
  for (const [name, value] of Object.entries(headers)) values.append(name, value);
  response.set_http_headers(values);
  request.finish_with_response(response);
}

export function registerResources(context, directory) {
  const resources = new Map();
  const byFile = new Map();
  const security = context.get_security_manager();
  security.register_uri_scheme_as_secure('sinammon');
  security.register_uri_scheme_as_cors_enabled('sinammon');
  context.register_uri_scheme('sinammon', request => {
    const uri = GLib.Uri.parse(request.get_uri(), GLib.UriFlags.NONE);
    const name = uri.get_path();
    const method = request.get_http_method() || 'GET';
    if (uri.get_host() !== 'app' || !['GET', 'HEAD'].includes(method)) { respond(request, { status: 404 }); return; }
    const media = name.startsWith('/media/') ? resources.get(name) : null;
    const filename = media?.filename || GLib.canonicalize_filename(directory + name, null);
    if (!media && (name.startsWith('/media/') || !filename.startsWith(directory + '/'))) { respond(request, { status: 404 }); return; }
    try {
      const file = Gio.File.new_for_path(filename);
      const info = file.query_info('standard::type,standard::size,standard::content-type', Gio.FileQueryInfoFlags.NONE, null);
      if (info.get_file_type() !== Gio.FileType.REGULAR) { respond(request, { status: 404 }); return; }
      const size = info.get_size();
      const extension = filename.split('.').at(-1);
      const mime = media?.mime || mimeTypes[extension] || Gio.content_type_get_mime_type(info.get_content_type());
      const range = byteRange(request.get_http_headers()?.get_one('Range'), size);
      if (range === false) { respond(request, { status: 416, headers: { 'Content-Range': `bytes */${size}` } }); return; }
      const length = range ? range.last - range.first + 1 : size;
      const headers = { 'Accept-Ranges': 'bytes', 'Content-Length': String(length) };
      if (range) headers['Content-Range'] = `bytes ${range.first}-${range.last}/${size}`;
      let stream = method === 'HEAD' ? Gio.MemoryInputStream.new() : file.read(null);
      if (range && method !== 'HEAD') {
        stream.seek(range.first, GLib.SeekType.SET, null);
        if (range.last < size - 1) {
          const data = stream.read_bytes(length, null);
          stream.close(null);
          stream = Gio.MemoryInputStream.new_from_bytes(data);
        }
      }
      respond(request, { stream, length: method === 'HEAD' ? 0 : length, mime, status: range ? 206 : 200, headers });
    } catch {
      respond(request, { status: 404 });
    }
  });

  return (filename, mime) => {
    if (!byFile.has(filename)) {
      const name = '/media/' + GLib.uuid_string_random();
      byFile.set(filename, name);
      resources.set(name, { filename, mime });
    }
    return origin + byFile.get(filename);
  };
}
