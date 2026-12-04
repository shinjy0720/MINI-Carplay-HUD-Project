package com.evo6.minihud.core;

import java.io.IOException;

/** 헤드유닛 명령 실행(HuShell 이 구현). 엔진 시험 때 다른 구현을 끼울 수 있게 분리. */
public interface ShellExec {
    HuShell.Result exec(String cmd, byte[] stdin, HuShell.Progress prog, long expectOut, long idleTimeoutMs) throws IOException;
}
