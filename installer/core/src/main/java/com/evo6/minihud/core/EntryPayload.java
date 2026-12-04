package com.evo6.minihud.core;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * EntryNav2 Android Auto (Jiraiya43/EntryNav2-Android-Auto) 설치 아카이브:
 * entrynav2-android-auto-&lt;버전&gt;-armhf.tar (0.12.0-rc.6 까지는 entry-aad-&lt;버전&gt;-armhf.tar).
 *
 * 아카이브 안: &lt;top&gt;/MD5SUMS, &lt;top&gt;/opt/aa/{entry-aad,aa-supervisor}, &lt;top&gt;/opt/hmi/data/ro/Plugins/EntryAad/*,
 * UPDATE(.sig), LICENSE.md, INSTALLATION.md. 개발자 설치 안내(docs/INSTALLATION.md)는 이 tar 를 헤드유닛 /tmp 에 올려
 * 그 자리에서 풀고 md5sum -c 로 확인한다 — 이 앱도 같은 tar 를 그대로 올린다.
 *
 * 받을 때: GitHub 자산 해시(없으면 릴리스의 &lt;이름&gt;.sha256)로 tar 를 검증하고, 안의 파일을 MD5SUMS 로 검증한다.
 * 설치되는 경로는 개발자 안내의 두 폴더(/opt/aa, /opt/hmi/data/ro/Plugins/EntryAad)만 허용한다.
 */
public final class EntryPayload {

    public static final String AA_DIR = "/opt/aa";
    public static final String PLUGIN_DIR = "/opt/hmi/data/ro/Plugins/EntryAad";
    static final String[] REQUIRED = {"opt/aa/entry-aad", "opt/aa/aa-supervisor", "opt/hmi/data/ro/Plugins/EntryAad/libEntryAad.so"};

    public final String version;     // 아카이브 이름의 버전(예: 0.13.0-rc.17)
    public final String top;         // tar 안 맨 위 폴더(예: entrynav2-android-auto-0.13.0-rc.17)
    public final String fileName;    // 원래 파일 이름
    public final byte[] tar;
    public final String md5;         // tar 전체의 MD5 (헤드유닛 BusyBox md5sum 으로 올린 뒤 확인)
    public final Map<String, byte[]> files;   // top/ 아래 상대 경로 → 내용

    private EntryPayload(String version, String top, String fileName, byte[] tar, Map<String, byte[]> files) {
        this.version = version; this.top = top; this.fileName = fileName; this.tar = tar; this.files = files;
        this.md5 = hex(digest("MD5", tar));
    }

    private static final Pattern NAME = Pattern.compile("(entrynav2-android-auto|entry-aad)-([0-9A-Za-z.+-]+)-armhf\\.tar");
    private static final Pattern SAFE = Pattern.compile("[A-Za-z0-9._/+-]+");

    public static Ota.Asset pickArchive(Ota.Release r) {
        for (Ota.Asset a : r.assets) if (NAME.matcher(a.name).matches()) return a;
        return null;
    }

    public static boolean isCached(Ota.Release r, File cacheRoot) {
        return new File(dir(r, cacheRoot), ".done").isFile();
    }

    private static File dir(Ota.Release r, File cacheRoot) { return new File(cacheRoot, "ENTRY_" + AaPayload.safe(r.tag)); }

    /** 선택 릴리스의 아카이브를 cacheRoot/ENTRY_&lt;태그&gt;/ 에 받아(있으면 재사용) 읽고 검증한다. */
    public static EntryPayload ensure(Ota.Release r, File cacheRoot, Ota.Log log) throws IOException {
        Ota.Asset a = pickArchive(r);
        if (a == null) throw new IOException("이 릴리스에 설치 아카이브(entrynav2-android-auto-…-armhf.tar)가 없습니다. 다른 버전을 고르세요.");
        File base = dir(r, cacheRoot);
        File tarFile = new File(base, a.name), done = new File(base, ".done");
        if (!done.isFile() || !tarFile.isFile()) {
            AaPayload.deleteRec(base);
            if (!base.mkdirs() && !base.isDirectory()) throw new IOException("폴더를 만들 수 없습니다: " + base);
            say(log, "EntryNav2 다운로드: " + r.tag + " / " + a.name);
            byte[] data = download(r, a, log);
            Files.write(tarFile.toPath(), data);
            //noinspection ResultOfMethodCallIgnored
            done.createNewFile();
        } else {
            say(log, "캐시 사용: " + r.tag + " (다운로드 생략)");
        }
        return load(a.name, Files.readAllBytes(tarFile.toPath()), log);
    }

    /** GitHub 자산 해시, 없으면 같은 릴리스의 "&lt;이름&gt;.sha256" 로 검증해서 받는다. */
    static byte[] download(Ota.Release r, Ota.Asset a, Ota.Log log) throws IOException {
        if (a.sha256 != null) return Ota.downloadAsset(a, log);
        Ota.Asset side = r.asset(a.name + ".sha256");
        if (side != null) {
            String text = new String(Ota.get(side.url, log), StandardCharsets.UTF_8).trim();
            String h = text.split("\\s+")[0].toLowerCase();
            if (h.matches("[0-9a-f]{64}")) return Ota.downloadAsset(new Ota.Asset(a.name, a.url, h), log);
        }
        return Ota.downloadAsset(a, log);   // 해시 없음: 경고만(안의 MD5SUMS 로 다시 확인)
    }

    /** tar 를 읽어 파일·경로·MD5SUMS 를 검증한다. */
    static EntryPayload load(String fileName, byte[] tar, Ota.Log log) throws IOException {
        java.util.regex.Matcher m = NAME.matcher(fileName);
        if (!m.matches()) throw new IOException("아카이브 이름이 이상합니다: " + fileName);
        String version = m.group(2), top = fileName.substring(0, fileName.length() - "-armhf.tar".length());
        Map<String, byte[]> files = new LinkedHashMap<>();
        int off = 0;
        while (off + 512 <= tar.length) {
            if (allZero(tar, off, 512)) break;
            String name = cstr(tar, off, 100), prefix = cstr(tar, off + 345, 155);
            if (!prefix.isEmpty()) name = prefix + "/" + name;
            long size = octal(tar, off + 124, 12);
            char type = (char) tar[off + 156];
            off += 512;
            if (size < 0 || off + size > tar.length) throw new IOException("아카이브가 잘렸습니다: " + name);
            while (name.endsWith("/")) name = name.substring(0, name.length() - 1);
            if (!name.equals(top) && !name.startsWith(top + "/")) throw new IOException("아카이브 안 경로가 이상합니다: " + name);
            String rel = name.equals(top) ? "" : name.substring(top.length() + 1);
            if (!rel.isEmpty() && (!SAFE.matcher(rel).matches() || rel.contains("..") || rel.startsWith("/")))
                throw new IOException("아카이브 안 경로가 이상합니다: " + name);
            if (type == '0' || type == 0) {
                byte[] d = new byte[(int) size];
                System.arraycopy(tar, off, d, 0, (int) size);
                if (!(rel.startsWith("opt/aa/") || rel.startsWith("opt/hmi/data/ro/Plugins/EntryAad/") || !rel.contains("/")))
                    throw new IOException("허용 폴더 밖의 파일이 있습니다: " + rel);
                files.put(rel, d);
            } else if (type != '5') {
                throw new IOException("아카이브에 일반 파일·폴더가 아닌 항목이 있습니다: " + name);
            }
            off += (int) ((size + 511) / 512 * 512);
        }
        for (String req : REQUIRED) if (!files.containsKey(req)) throw new IOException("아카이브에 " + req + " 가 없습니다.");
        byte[] sums = files.get("MD5SUMS");
        if (sums == null) throw new IOException("아카이브에 MD5SUMS 가 없습니다.");
        int checked = 0;
        for (String line : new String(sums, StandardCharsets.UTF_8).split("\n")) {
            String t = line.trim();
            if (t.isEmpty()) continue;
            String[] p = t.split("\\s+\\*?", 2);
            if (p.length != 2) throw new IOException("MD5SUMS 줄이 이상합니다: " + t);
            byte[] d = files.get(p[1].trim());
            if (d == null) throw new IOException("MD5SUMS 의 파일이 아카이브에 없습니다: " + p[1]);
            if (!hex(digest("MD5", d)).equalsIgnoreCase(p[0])) throw new IOException("아카이브 손상(MD5 불일치): " + p[1]);
            checked++;
        }
        for (String rel : files.keySet())
            if (rel.startsWith("opt/") && !new String(sums, StandardCharsets.UTF_8).contains("  " + rel + "\n"))
                throw new IOException("MD5SUMS 에 없는 설치 파일이 있습니다: " + rel);
        byte[] elf = files.get("opt/aa/entry-aad");
        if (elf.length < 20 || elf[0] != 0x7f || elf[1] != 'E' || elf[2] != 'L' || elf[3] != 'F' || elf[18] != 0x28)
            throw new IOException("entry-aad 가 ARM 프로그램이 아닙니다.");
        say(log, "EntryNav2 " + version + ": " + files.size() + "개 파일, MD5SUMS " + checked + "개 검증 완료"
                + (files.containsKey("UPDATE.sig") ? " (개발자 서명 포함)" : ""));
        return new EntryPayload(version, top, fileName, tar, files);
    }

    // ------------------------------------------------------------------ util

    private static boolean allZero(byte[] b, int off, int n) {
        for (int i = 0; i < n; i++) if (b[off + i] != 0) return false;
        return true;
    }

    private static String cstr(byte[] b, int off, int n) {
        int e = off;
        while (e < off + n && b[e] != 0) e++;
        return new String(b, off, e - off, StandardCharsets.US_ASCII);
    }

    private static long octal(byte[] b, int off, int n) {
        long v = 0;
        boolean any = false;
        for (int i = off; i < off + n; i++) {
            int c = b[i] & 0xff;
            if (c == 0 || c == ' ') { if (any) break; else continue; }
            if (c < '0' || c > '7') return -1;
            v = v * 8 + (c - '0');
            any = true;
        }
        return v;
    }

    static byte[] digest(String alg, byte[] d) {
        try { return MessageDigest.getInstance(alg).digest(d); } catch (Exception e) { throw new RuntimeException(e); }
    }

    static String hex(byte[] h) {
        StringBuilder sb = new StringBuilder(h.length * 2);
        for (byte x : h) sb.append(Character.forDigit((x >> 4) & 0xf, 16)).append(Character.forDigit(x & 0xf, 16));
        return sb.toString();
    }

    private static void say(Ota.Log log, String s) { if (log != null) log.line(s); }
}
