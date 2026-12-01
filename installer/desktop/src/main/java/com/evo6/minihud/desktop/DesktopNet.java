package com.evo6.minihud.desktop;

import java.io.IOException;
import java.io.InputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** 데스크톱용 네트워크 유틸. PC는 어댑터 바인딩이 필요 없어 일반 소켓만 쓴다. */
final class DesktopNet {
    private DesktopNet() {}

    static final String HU_LINK_LOCAL_PREFIX = "169.254.199.";
    static final int MODE_WIRED = 0, MODE_WIRELESS = 1;

    static boolean isWireless(NetworkInterface ni) {
        String s;
        try { s = (ni.getName() + " " + ni.getDisplayName()).toLowerCase(); }
        catch (Exception e) { s = ni.getName().toLowerCase(); }
        return s.contains("wi-fi") || s.contains("wifi") || s.contains("wlan")
                || s.contains("wireless") || s.contains("802.11");
    }

    static List<String> localIPv4(int mode) {
        List<String> match = new ArrayList<>(), all = new ArrayList<>();
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                boolean wl = isWireless(ni);
                for (InetAddress a : Collections.list(ni.getInetAddresses())) {
                    if (!(a instanceof Inet4Address)) continue;
                    String ip = a.getHostAddress();
                    all.add(ip);
                    if ((mode == MODE_WIRELESS) == wl) match.add(ip);
                }
            }
        } catch (Exception ignored) {}
        return match.isEmpty() ? all : match;
    }

    static Socket open(String host, int port, int timeoutMs) throws IOException {
        Socket s = new Socket();
        try {
            s.connect(new InetSocketAddress(host, port), timeoutMs);
        } catch (IOException e) {
            try { s.close(); } catch (IOException ignored) {}
            throw e;
        }
        s.setTcpNoDelay(true);
        s.setKeepAlive(true);
        return s;
    }

    /** JSch가 쓸 소켓 팩토리 (일반 소켓). */
    static com.jcraft.jsch.SocketFactory jsch(final int timeoutMs) {
        return new com.jcraft.jsch.SocketFactory() {
            @Override public Socket createSocket(String host, int port) throws IOException { return open(host, port, timeoutMs); }
            @Override public InputStream getInputStream(Socket s) throws IOException { return s.getInputStream(); }
            @Override public java.io.OutputStream getOutputStream(Socket s) throws IOException { return s.getOutputStream(); }
        };
    }
}
