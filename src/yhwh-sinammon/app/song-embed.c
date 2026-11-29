#include <webkit2/webkit-web-extension.h>

static gboolean add_song_referrer(WebKitWebPage *page, WebKitURIRequest *request,
                                   WebKitURIResponse *redirect, gpointer user_data)
{
    const char *workspace_uri;
    const char *referrer;
    g_autoptr(GVariant) songs = NULL;
    g_variant_get(user_data, "(&s&s@as)", &workspace_uri, &referrer, &songs);

    if (redirect || g_strcmp0(webkit_web_page_get_uri(page), workspace_uri) != 0)
        return FALSE;

    const char *uri = webkit_uri_request_get_uri(request);
    GVariantIter iterator;
    const char *song;
    g_variant_iter_init(&iterator, songs);
    while (g_variant_iter_next(&iterator, "&s", &song)) {
        if (g_strcmp0(uri, song) == 0) {
            SoupMessageHeaders *headers = webkit_uri_request_get_http_headers(request);
            soup_message_headers_replace(headers, "Referer", referrer);
            break;
        }
    }
    return FALSE;
}

static void unref_config(gpointer user_data, GClosure *closure G_GNUC_UNUSED)
{
    g_variant_unref(user_data);
}

static void attach_to_page(WebKitWebExtension *extension G_GNUC_UNUSED, WebKitWebPage *page, gpointer user_data)
{
    g_signal_connect_data(page, "send-request", G_CALLBACK(add_song_referrer),
                          g_variant_ref(user_data), unref_config, 0);
}

G_MODULE_EXPORT void webkit_web_extension_initialize_with_user_data(WebKitWebExtension *extension,
                                                                   const GVariant *user_data)
{
    // Only the web process can change the headers on an iframe's request.
    g_signal_connect_data(extension, "page-created", G_CALLBACK(attach_to_page),
                          g_variant_ref((GVariant *)user_data), unref_config, 0);
}
