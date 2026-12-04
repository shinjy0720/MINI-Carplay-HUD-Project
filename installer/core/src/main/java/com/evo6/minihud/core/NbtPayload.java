package com.evo6.minihud.core;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * NBT AA/CP (JayJay3071/nbt-android-auto) payload: 릴리스의 Python 패키지(…Python….zip)를 받아
 * 그 안의 payload/manifest.json 을 읽는다. 개발자 설치 프로그램(nbt_aa_installer.py)이 쓰는 것과 같은 파일·같은 목록.
 *
 * manifest.json: {"version": "...", "files": [{"source": "rt/…", "target": "/var/opt/hmi/data/rw/…", "mode": "700",
 *                 "size": n, "sha256": "…"}, …]}
 * 모든 파일을 manifest 의 sha256 으로 검증하고, target 은 개발자 설치 프로그램이 건드리는 두 폴더 안만 허용한다.
 */
public final class NbtPayload {

    public static final String RT_DIR = "/var/opt/hmi/data/rw/NbtAndroidAutoRT";
    public static final String PLUGIN_DIR = "/var/opt/hmi/data/rw/Plugins/NbtAndroidAuto";

    /** manifest 의 파일 1개(데이터는 검증 후 메모리에). */
    public static final class Entry {
        public final String source, target, mode;
        public final byte[] data;
        Entry(String source, String target, String mode, byte[] data) {
            this.source = source; this.target = target; this.mode = mode; this.data = data;
        }
        public String leaf() { return target.substring(target.lastIndexOf('/') + 1); }
    }

    public final String version;
    public final List<Entry> files;
    /** payload/rt/PERMISSION-valinet-binary-releases.txt (없으면 null) — 설치 때 로그에 그대로 보여 준다. */
    public final String permission;

    private NbtPayload(String version, List<Entry> files, String permission) {
        this.version = version; this.files = files; this.permission = permission;
    }

    private static final Pattern SAFE_PATH = Pattern.compile("[A-Za-z0-9._/+-]+");
    private static final Pattern MODE = Pattern.compile("[0-7]{3}");
    private static final Pattern SHA = Pattern.compile("[0-9a-f]{64}");

    /** 릴리스에서 설치용 Python 패키지 zip 자산을 고른다(없으면 null). */
    public static Ota.Asset pickPackage(Ota.Release r) {
        for (Ota.Asset a : r.assets) {
            String n = a.name.toLowerCase();
            if (n.endsWith(".zip") && n.contains("python")) return a;
        }
        return null;
    }

    /**
     * 선택 릴리스의 payload 를 cacheRoot/NBT_JJ_<태그>/ 에 받아(있으면 재사용) 읽고 검증한다.
     */
    public static NbtPayload ensure(Ota.Release r, File cacheRoot, Ota.Log log) throws IOException {
        Ota.Asset pkg = pickPackage(r);
        if (pkg == null) throw new IOException("이 릴리스에 설치용 Python 패키지(…Python….zip)가 없습니다. 다른 버전을 고르세요.");
        File base = new File(cacheRoot, "NBT_JJ_" + AaPayload.safe(r.tag));
        File done = new File(base, ".done");
        if (!done.isFile()) {
            AaPayload.deleteRec(base);
            if (!base.mkdirs() && !base.isDirectory()) throw new IOException("폴더를 만들 수 없습니다: " + base);
            say(log, "NBT AA/CP 다운로드: " + r.tag + " / " + pkg.name);
            byte[] zip = Ota.downloadVerified(r, pkg, log);
            Ota.unzipTo(zip, new File(base, "pkg"), log);
            //noinspection ResultOfMethodCallIgnored
            done.createNewFile();
        } else {
            say(log, "캐시 사용: " + r.tag + " (다운로드 생략)");
        }
        File manifest = findManifest(new File(base, "pkg"));
        if (manifest == null) throw new IOException("패키지에 payload/manifest.json 이 없습니다.");
        return load(manifest.getParentFile(), log);
    }

    public static boolean isCached(Ota.Release r, File cacheRoot) {
        return new File(new File(cacheRoot, "NBT_JJ_" + AaPayload.safe(r.tag)), ".done").isFile();
    }

    /** payload 폴더(manifest.json 이 있는 곳)를 읽고 모든 파일을 검증한다. */
    static NbtPayload load(File dir, Ota.Log log) throws IOException {
        String json = new String(Files.readAllBytes(new File(dir, "manifest.json").toPath()), "UTF-8");
        String version = Ota.firstString(json, "version");
        int fi = json.indexOf("\"files\"");
        if (fi < 0) throw new IOException("manifest.json 에 files 가 없습니다.");
        List<Entry> out = new ArrayList<>();
        Matcher m = Pattern.compile("\\{[^{}]*\\}").matcher(json.substring(fi));
        while (m.find()) {
            String o = m.group();
            String source = Ota.firstString(o, "source"), target = Ota.firstString(o, "target");
            String mode = Ota.firstString(o, "mode"), sha = Ota.firstString(o, "sha256");
            if (source == null || target == null || mode == null || sha == null)
                throw new IOException("manifest.json 항목이 이상합니다: " + o);
            sha = sha.toLowerCase();
            if (!SAFE_PATH.matcher(source).matches() || source.startsWith("/") || source.contains(".."))
                throw new IOException("manifest 의 source 경로가 이상합니다: " + source);
            if (!SAFE_PATH.matcher(target).matches() || target.contains("..")
                    || !(target.startsWith(RT_DIR + "/") || target.startsWith(PLUGIN_DIR + "/")))
                throw new IOException("manifest 가 허용 폴더 밖에 쓰려고 합니다: " + target);
            if (!MODE.matcher(mode).matches()) throw new IOException("manifest 의 mode 가 이상합니다: " + mode);
            if (!SHA.matcher(sha).matches()) throw new IOException("manifest 의 sha256 이 이상합니다: " + source);
            File f = new File(dir, source);
            if (!f.isFile()) throw new IOException("payload 에 파일이 없습니다: " + source);
            byte[] data = Files.readAllBytes(f.toPath());
            if (!Ota.sha256(data).equals(sha)) throw new IOException("payload 손상(sha256 불일치): " + source);
            out.add(new Entry(source, target, mode, data));
        }
        if (out.isEmpty()) throw new IOException("manifest.json 에 파일이 없습니다.");
        boolean plugin = false, service = false;
        for (Entry e : out) {
            if (e.target.endsWith(".manifest") && e.target.startsWith(PLUGIN_DIR + "/")) plugin = true;
            if (e.target.equals(RT_DIR + "/native_service")) service = true;
        }
        if (!plugin || !service) throw new IOException("payload 가 완전하지 않습니다(플러그인 manifest 또는 native_service 없음).");
        File perm = new File(dir, "rt/PERMISSION-valinet-binary-releases.txt");
        String permission = perm.isFile() ? new String(Files.readAllBytes(perm.toPath()), "UTF-8") : null;
        say(log, "패키지 " + (version == null ? "?" : version) + ", " + out.size() + "개 파일 — 모두 SHA-256 검증 완료");
        return new NbtPayload(version == null ? "?" : version, out, permission);
    }

    private static File findManifest(File dir) {
        File[] ch = dir.listFiles();
        if (ch == null) return null;
        for (File f : ch) if (f.isFile() && f.getName().equals("manifest.json") && dir.getName().equals("payload")) return f;
        for (File f : ch) if (f.isDirectory()) { File r = findManifest(f); if (r != null) return r; }
        return null;
    }

    private static void say(Ota.Log log, String s) { if (log != null) log.line(s); }
}
