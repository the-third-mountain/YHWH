package com.thedynamiclinker.yhwh;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import androidx.core.content.FileProvider;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.File;
import java.io.IOException;

@CapacitorPlugin(name = "WorkspaceViewer")
public class WorkspaceViewerPlugin extends Plugin {
    @PluginMethod
    public void open(PluginCall call) {
        Uri uri = Uri.parse(call.getString("uri", ""));
        if (!"file".equals(uri.getScheme()) || uri.getPath() == null) {
            call.reject("Choose a saved workspace file.");
            return;
        }

        try {
            File file = new File(uri.getPath()).getCanonicalFile();
            File legacyRoot = new File(getContext().getFilesDir(), "YHWH");
            if (!file.isFile() || (!inside(file, legacyRoot) && !inside(file, getContext().getExternalFilesDir(null)))) {
                call.reject("Choose a saved workspace file.");
                return;
            }
            Uri content = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", file);
            Intent intent = new Intent(Intent.ACTION_VIEW)
                .setDataAndType(content, getContext().getContentResolver().getType(content))
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            getActivity().startActivity(intent);
            call.resolve(new JSObject().put("opened", true));
        } catch (ActivityNotFoundException error) {
            call.resolve(new JSObject().put("opened", false));
        } catch (IOException | IllegalArgumentException | SecurityException error) {
            call.reject("Android could not open this workspace file.", error);
        }
    }

    private boolean inside(File file, File directory) throws IOException {
        return directory != null && file.getPath().startsWith(directory.getCanonicalPath() + File.separator);
    }
}
