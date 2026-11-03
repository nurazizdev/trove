"""Windows Job Object helper: run a child process in a job so the whole tree is killed together
and a memory cap is enforced by the kernel.

`subprocess` timeouts kill only the direct child; a grader that spawns bash -> python leaves
grandchildren holding the pipes, and `communicate()` hangs. Assigning the child to a Job Object
with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE means closing the job handle terminates every descendant.
JOB_OBJECT_LIMIT_PROCESS_MEMORY caps per-process commit.

On non-Windows this module is unused (the local provider uses process groups and setrlimit).
"""

from __future__ import annotations

import sys

if sys.platform == "win32":  # pragma: no cover - exercised only on Windows
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    JobObjectExtendedLimitInformation = 9
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
    JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
    JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
    PROCESS_SET_QUOTA = 0x0100
    PROCESS_TERMINATE = 0x0001

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
            ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.POINTER(wintypes.ULONG)),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    class JobObject:
        """A Windows Job Object that kills all member processes when closed."""

        def __init__(self, memory_mb: int | None = None, pids: int | None = None) -> None:
            self._handle = kernel32.CreateJobObjectW(None, None)
            if not self._handle:
                raise ctypes.WinError(ctypes.get_last_error())
            self._memory_limit = int(memory_mb) * 1024 * 1024 if memory_mb is not None else None
            info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if memory_mb is not None:
                # Cap both a single process and the whole job (a bomb spread across processes).
                info.BasicLimitInformation.LimitFlags |= (
                    JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_JOB_MEMORY
                )
                info.ProcessMemoryLimit = self._memory_limit
                info.JobMemoryLimit = self._memory_limit
            if pids is not None:
                info.BasicLimitInformation.LimitFlags |= JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                info.BasicLimitInformation.ActiveProcessLimit = int(pids)
            if not kernel32.SetInformationJobObject(
                self._handle,
                JobObjectExtendedLimitInformation,
                ctypes.byref(info),
                ctypes.sizeof(info),
            ):
                err = ctypes.get_last_error()
                kernel32.CloseHandle(self._handle)
                raise ctypes.WinError(err)

        def assign(self, pid: int) -> bool:
            """Assign a process to the job. Returns False if the process already exited."""
            proc = kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
            if not proc:
                return False
            try:
                return bool(kernel32.AssignProcessToJobObject(self._handle, proc))
            finally:
                kernel32.CloseHandle(proc)

        def hit_memory_limit(self) -> bool:
            """Whether peak memory reached the configured limit (so a kill was likely an OOM)."""
            if not self._handle or self._memory_limit is None:
                return False
            info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            if not kernel32.QueryInformationJobObject(
                self._handle,
                JobObjectExtendedLimitInformation,
                ctypes.byref(info),
                ctypes.sizeof(info),
                None,
            ):
                return False
            peak = max(int(info.PeakProcessMemoryUsed), int(info.PeakJobMemoryUsed))
            return peak >= int(self._memory_limit * 0.98)

        def terminate(self) -> None:
            if self._handle:
                kernel32.TerminateJobObject(self._handle, 1)

        def close(self) -> None:
            if self._handle:
                kernel32.CloseHandle(self._handle)
                self._handle = None

        def __enter__(self) -> JobObject:
            return self

        def __exit__(self, *exc: object) -> None:
            self.terminate()
            self.close()

else:  # pragma: no cover - placeholder so imports succeed on POSIX

    class JobObject:  # type: ignore[no-redef]
        def __init__(self, memory_mb: int | None = None, pids: int | None = None) -> None:
            raise RuntimeError("JobObject is Windows-only")
