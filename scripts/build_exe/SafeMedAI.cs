using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace SafeMedLauncher
{
    internal static class NativeMethods
    {
        public const int JobObjectExtendedLimitInformation = 9;
        public const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000;

        [StructLayout(LayoutKind.Sequential)]
        public struct JOBOBJECT_BASIC_LIMIT_INFORMATION
        {
            public long PerProcessUserTimeLimit;
            public long PerJobUserTimeLimit;
            public uint LimitFlags;
            public UIntPtr MinimumWorkingSetSize;
            public UIntPtr MaximumWorkingSetSize;
            public uint ActiveProcessLimit;
            public UIntPtr Affinity;
            public uint PriorityClass;
            public uint SchedulingClass;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct IO_COUNTERS
        {
            public ulong ReadOperationCount;
            public ulong WriteOperationCount;
            public ulong OtherOperationCount;
            public ulong ReadTransferCount;
            public ulong WriteTransferCount;
            public ulong OtherTransferCount;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        {
            public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
            public IO_COUNTERS IoInfo;
            public UIntPtr ProcessMemoryLimit;
            public UIntPtr JobMemoryLimit;
            public UIntPtr PeakProcessMemoryUsed;
            public UIntPtr PeakJobMemoryUsed;
        }

        public delegate bool ConsoleCtrlHandlerDelegate(int ctrlType);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool SetInformationJobObject(
            IntPtr hJob,
            int infoType,
            IntPtr lpJobObjectInfo,
            uint cbJobObjectInfoLength);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool CloseHandle(IntPtr hObject);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool SetConsoleCtrlHandler(ConsoleCtrlHandlerDelegate handler, bool add);
    }

    internal static class Program
    {
        private const string BackendHost = "127.0.0.1";
        private static int _port = 8000;
        private static bool _openBrowser = true;
        private static int _healthTimeoutSeconds = 180;

        private static readonly object _logLock = new object();
        private static readonly object _shutdownLock = new object();
        private static Process _backendProc;
        private static IntPtr _jobHandle = IntPtr.Zero;
        private static volatile bool _shuttingDown;
        private static NativeMethods.ConsoleCtrlHandlerDelegate _ctrlHandler;

        private static void Log(string message)
        {
            lock (_logLock)
            {
                Console.WriteLine(message);
            }
        }

        private static int Main(string[] args)
        {
            try
            {
                Console.OutputEncoding = Encoding.UTF8;
            }
            catch
            {
            }

            try
            {
                Console.Title = "SAFEMED";
            }
            catch
            {
            }

            ParseArgs(args);

            string rootDir = Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory)
                .TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
            string backendDir = Path.Combine(rootDir, "backend");
            string frontendIndex = Path.Combine(rootDir, "frontend", "dist", "index.html");
            string rootEnv = Path.Combine(rootDir, ".env");
            string backendEnv = Path.Combine(backendDir, ".env");

            string baseUrl = string.Format("http://{0}:{1}", BackendHost, _port);
            string healthUrl = baseUrl + "/api/health";

            Log(new string('=', 70));
            Log("   SAFEMED - Clinical Literature & Evidence Assistant");
            Log(new string('=', 70));

            if (!Directory.Exists(backendDir))
            {
                Log(string.Format("[SAFEMED] Error: 'backend' folder not found next to SAFEMED.exe ({0}).", rootDir));
                Log("[SAFEMED] Please extract the entire SAFEMED.zip folder before running SAFEMED.exe.");
                WaitBeforeExitOnError();
                return 1;
            }

            // If SAFEMED is already running on this port, open the browser and exit cleanly.
            if (IsHealthOk(healthUrl, 1500))
            {
                Log(string.Format("[SAFEMED] Already running at {0}", baseUrl));
                if (_openBrowser)
                {
                    OpenBrowser(baseUrl);
                }
                return 0;
            }

            if (!File.Exists(frontendIndex))
            {
                Log("[SAFEMED] Warning: frontend/dist/index.html not found.");
            }

            string pythonExe = EnsurePythonEnvironment(rootDir, backendDir);
            if (string.IsNullOrEmpty(pythonExe))
            {
                WaitBeforeExitOnError();
                return 1;
            }

            Dictionary<string, string> envVars = LoadEnv(rootEnv, backendEnv);
            envVars["PYTHONUNBUFFERED"] = "1";
            envVars["PYTHONIOENCODING"] = "utf-8";
            envVars["SAFEMED_SERVE_UI"] = "1";

            SetupShutdownHandlers();
            _jobHandle = CreateKillOnCloseJob();

            Log(string.Format("[SAFEMED] Starting local clinical server at {0}...", baseUrl));

            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = pythonExe;
            psi.Arguments = string.Format(
                "-u -m uvicorn src.api.app:app --host {0} --port {1}",
                BackendHost,
                _port);
            psi.WorkingDirectory = backendDir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            psi.RedirectStandardOutput = true;
            psi.RedirectStandardError = true;
            psi.StandardOutputEncoding = Encoding.UTF8;
            psi.StandardErrorEncoding = Encoding.UTF8;

            foreach (KeyValuePair<string, string> kv in envVars)
            {
                psi.EnvironmentVariables[kv.Key] = kv.Value;
            }

            try
            {
                _backendProc = new Process();
                _backendProc.StartInfo = psi;
                _backendProc.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        Log("[Server] " + e.Data);
                    }
                };
                _backendProc.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        Log("[Server] " + e.Data);
                    }
                };

                _backendProc.Start();
                if (_jobHandle != IntPtr.Zero)
                {
                    NativeMethods.AssignProcessToJobObject(_jobHandle, _backendProc.Handle);
                }
                _backendProc.BeginOutputReadLine();
                _backendProc.BeginErrorReadLine();
            }
            catch (Exception ex)
            {
                Log("[SAFEMED] Failed to start server: " + ex.Message);
                Shutdown();
                WaitBeforeExitOnError();
                return 1;
            }

            Log("[SAFEMED] Loading biomedical literature index and safety filter (typically 30-75s)...");
            bool healthy = WaitForBackend(healthUrl, _healthTimeoutSeconds);

            if (_shuttingDown)
            {
                return 0;
            }

            if (_backendProc.HasExited)
            {
                Log(string.Format("[SAFEMED] Server exited unexpectedly with code {0}.", _backendProc.ExitCode));
                Shutdown();
                WaitBeforeExitOnError();
                return 1;
            }

            if (healthy)
            {
                Log("");
                Log(new string('=', 70));
                Log("  SAFEMED is ONLINE and ready!");
                Log(string.Format("    - Open in browser: {0}", baseUrl));
                Log(new string('=', 70));
                Log("  Keep this window open while using SAFEMED.");
                Log("  Press Ctrl+C or close this window to stop SAFEMED.");
                Log("");
                if (_openBrowser)
                {
                    OpenBrowser(baseUrl);
                }
            }
            else
            {
                Log(string.Format("[SAFEMED] Still initializing after {0}s.", _healthTimeoutSeconds));
                Log(string.Format("[SAFEMED] Wait a moment and open: {0}", baseUrl));
                if (_openBrowser)
                {
                    OpenBrowser(baseUrl);
                }
            }

            try
            {
                _backendProc.WaitForExit();
            }
            catch
            {
            }

            if (!_shuttingDown)
            {
                int exitCode = 0;
                try
                {
                    exitCode = _backendProc.ExitCode;
                }
                catch
                {
                }
                Log(string.Format("[SAFEMED] Server stopped (exit code {0}).", exitCode));
                Shutdown();
                if (exitCode != 0)
                {
                    WaitBeforeExitOnError();
                    return exitCode;
                }
            }

            return 0;
        }

        private static string EnsurePythonEnvironment(string rootDir, string backendDir)
        {
            string venvDir = Path.Combine(rootDir, ".venv");
            string venvPython = Path.Combine(venvDir, "Scripts", "python.exe");
            string venvUvicorn = Path.Combine(venvDir, "Scripts", "uvicorn.exe");
            string readyMarker = Path.Combine(venvDir, ".safemed_ready");
            string requirementsPath = Path.Combine(backendDir, "requirements.txt");

            // Fast path: existing .venv already has Python + uvicorn ready.
            if (File.Exists(venvPython) && (File.Exists(readyMarker) || File.Exists(venvUvicorn)))
            {
                return venvPython;
            }

            Log("[SAFEMED] First-time setup detected on this PC.");
            Log("[SAFEMED] Setting up local Python environment automatically (only happens once)...");

            if (!File.Exists(venvPython))
            {
                string sysPython;
                string sysPythonArgsPrefix;
                if (!FindSystemPython(out sysPython, out sysPythonArgsPrefix))
                {
                    Log("[SAFEMED] Error: Python 3 is not installed on this computer.");
                    Log("[SAFEMED] Please install Python 3 from https://www.python.org/downloads/");
                    Log("[SAFEMED] (Check 'Add Python to PATH' during installation), then double-click SAFEMED.exe again.");
                    return null;
                }

                Log(string.Format("[SAFEMED] Using Python: {0} {1}", sysPython, sysPythonArgsPrefix).Trim());
                Log("[SAFEMED] Creating .venv virtual environment...");
                string venvArgs = string.IsNullOrEmpty(sysPythonArgsPrefix)
                    ? string.Format("-m venv \"{0}\"", venvDir)
                    : string.Format("{0} -m venv \"{1}\"", sysPythonArgsPrefix, venvDir);

                int rc = RunAndStream(sysPython, venvArgs, rootDir, "Setup");
                if (rc != 0 || !File.Exists(venvPython))
                {
                    Log("[SAFEMED] Error: Failed to create virtual environment.");
                    return null;
                }
            }

            if (File.Exists(requirementsPath))
            {
                Log("[SAFEMED] Installing required libraries (first run only, may take 2-5 minutes)...");
                int rc = RunAndStream(
                    venvPython,
                    string.Format("-m pip install -r \"{0}\"", requirementsPath),
                    rootDir,
                    "Setup");
                if (rc != 0)
                {
                    Log("[SAFEMED] Error: Failed to install required Python packages.");
                    Log("[SAFEMED] Check your internet connection and double-click SAFEMED.exe again.");
                    return null;
                }
            }

            try
            {
                File.WriteAllText(readyMarker, DateTime.UtcNow.ToString("o"), Encoding.UTF8);
            }
            catch
            {
            }

            Log("[SAFEMED] First-time setup complete!");
            return venvPython;
        }

        private static bool FindSystemPython(out string exePath, out string argsPrefix)
        {
            List<KeyValuePair<string, string>> candidates = new List<KeyValuePair<string, string>>();

            // 1. Windows Python launcher (py -3)
            candidates.Add(new KeyValuePair<string, string>("py", "-3"));

            // 2. python.exe on PATH (skip Windows Store redirect stub)
            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? string.Empty;
            foreach (string dir in pathEnv.Split(Path.PathSeparator))
            {
                if (string.IsNullOrWhiteSpace(dir))
                {
                    continue;
                }
                string trimmed = dir.Trim();
                if (trimmed.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    continue;
                }
                try
                {
                    string cand = Path.Combine(trimmed, "python.exe");
                    if (File.Exists(cand))
                    {
                        candidates.Add(new KeyValuePair<string, string>(cand, ""));
                    }
                }
                catch
                {
                }
            }

            // 3. Common per-user install folders
            string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (!string.IsNullOrEmpty(localAppData))
            {
                string[] searchRoots = new string[]
                {
                    Path.Combine(localAppData, "Python"),
                    Path.Combine(localAppData, "Programs", "Python"),
                };
                foreach (string root in searchRoots)
                {
                    if (!Directory.Exists(root))
                    {
                        continue;
                    }
                    try
                    {
                        foreach (string sub in Directory.GetDirectories(root))
                        {
                            string cand = Path.Combine(sub, "python.exe");
                            if (File.Exists(cand))
                            {
                                candidates.Add(new KeyValuePair<string, string>(cand, ""));
                            }
                        }
                    }
                    catch
                    {
                    }
                }
            }

            foreach (KeyValuePair<string, string> pair in candidates)
            {
                if (IsWorkingPython3(pair.Key, pair.Value))
                {
                    exePath = pair.Key;
                    argsPrefix = pair.Value;
                    return true;
                }
            }

            exePath = null;
            argsPrefix = "";
            return false;
        }

        private static bool IsWorkingPython3(string exe, string argsPrefix)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = exe;
                psi.Arguments = string.IsNullOrEmpty(argsPrefix) ? "--version" : argsPrefix + " --version";
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                using (Process p = Process.Start(psi))
                {
                    if (p == null)
                    {
                        return false;
                    }
                    string output = p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd();
                    if (!p.WaitForExit(5000))
                    {
                        try { p.Kill(); } catch { }
                        return false;
                    }
                    return p.ExitCode == 0 && output.IndexOf("Python 3.", StringComparison.OrdinalIgnoreCase) >= 0;
                }
            }
            catch
            {
                return false;
            }
        }

        private static int RunAndStream(string exe, string arguments, string workingDir, string prefix)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = exe;
                psi.Arguments = arguments;
                psi.WorkingDirectory = workingDir;
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                psi.StandardOutputEncoding = Encoding.UTF8;
                psi.StandardErrorEncoding = Encoding.UTF8;

                using (Process p = new Process())
                {
                    p.StartInfo = psi;
                    p.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e)
                    {
                        if (!string.IsNullOrEmpty(e.Data))
                        {
                            Log("[" + prefix + "] " + e.Data);
                        }
                    };
                    p.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
                    {
                        if (!string.IsNullOrEmpty(e.Data))
                        {
                            Log("[" + prefix + "] " + e.Data);
                        }
                    };
                    p.Start();
                    p.BeginOutputReadLine();
                    p.BeginErrorReadLine();
                    p.WaitForExit();
                    return p.ExitCode;
                }
            }
            catch (Exception ex)
            {
                Log("[" + prefix + "] Error: " + ex.Message);
                return 1;
            }
        }

        private static void ParseArgs(string[] args)
        {
            for (int i = 0; i < args.Length; i++)
            {
                string arg = args[i];
                if (string.Equals(arg, "--no-browser", StringComparison.OrdinalIgnoreCase))
                {
                    _openBrowser = false;
                }
                else if (string.Equals(arg, "--port", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Length)
                {
                    int parsed;
                    if (int.TryParse(args[++i], out parsed) && parsed > 0 && parsed < 65536)
                    {
                        _port = parsed;
                    }
                }
                else if (string.Equals(arg, "--timeout", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Length)
                {
                    int parsed;
                    if (int.TryParse(args[++i], out parsed) && parsed >= 5)
                    {
                        _healthTimeoutSeconds = parsed;
                    }
                }
            }
        }

        private static Dictionary<string, string> LoadEnv(string rootEnv, string backendEnv)
        {
            Dictionary<string, string> result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            if (File.Exists(rootEnv) && !File.Exists(backendEnv))
            {
                try
                {
                    File.Copy(rootEnv, backendEnv, false);
                }
                catch
                {
                }
            }

            string envPath = File.Exists(rootEnv) ? rootEnv : backendEnv;
            if (File.Exists(envPath))
            {
                try
                {
                    string[] lines = File.ReadAllLines(envPath, Encoding.UTF8);
                    foreach (string rawLine in lines)
                    {
                        string line = rawLine.Trim();
                        if (line.Length == 0 || line.StartsWith("#"))
                        {
                            continue;
                        }
                        int eqIdx = line.IndexOf('=');
                        if (eqIdx <= 0)
                        {
                            continue;
                        }
                        string key = line.Substring(0, eqIdx).Trim();
                        string val = line.Substring(eqIdx + 1).Trim();
                        if (val.Length >= 2 &&
                            ((val[0] == '"' && val[val.Length - 1] == '"') ||
                             (val[0] == '\'' && val[val.Length - 1] == '\'')))
                        {
                            val = val.Substring(1, val.Length - 2);
                        }
                        if (key.Length > 0 && string.IsNullOrEmpty(Environment.GetEnvironmentVariable(key)))
                        {
                            result[key] = val;
                        }
                    }
                }
                catch (Exception ex)
                {
                    Log("[SAFEMED] Warning reading configuration: " + ex.Message);
                }
            }

            return result;
        }

        private static IntPtr CreateKillOnCloseJob()
        {
            try
            {
                IntPtr job = NativeMethods.CreateJobObject(IntPtr.Zero, null);
                if (job == IntPtr.Zero)
                {
                    return IntPtr.Zero;
                }

                NativeMethods.JOBOBJECT_EXTENDED_LIMIT_INFORMATION info =
                    new NativeMethods.JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
                info.BasicLimitInformation.LimitFlags = NativeMethods.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;

                int length = Marshal.SizeOf(typeof(NativeMethods.JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
                IntPtr ptr = Marshal.AllocHGlobal(length);
                try
                {
                    Marshal.StructureToPtr(info, ptr, false);
                    if (!NativeMethods.SetInformationJobObject(
                        job,
                        NativeMethods.JobObjectExtendedLimitInformation,
                        ptr,
                        (uint)length))
                    {
                        NativeMethods.CloseHandle(job);
                        return IntPtr.Zero;
                    }
                }
                finally
                {
                    Marshal.FreeHGlobal(ptr);
                }

                return job;
            }
            catch
            {
                return IntPtr.Zero;
            }
        }

        private static void SetupShutdownHandlers()
        {
            Console.CancelKeyPress += delegate(object sender, ConsoleCancelEventArgs e)
            {
                e.Cancel = true;
                Log("");
                Log("[SAFEMED] Shutting down...");
                Shutdown();
            };

            _ctrlHandler = delegate(int ctrlType)
            {
                if (ctrlType == 2 || ctrlType == 5 || ctrlType == 6)
                {
                    Shutdown();
                }
                return false;
            };
            NativeMethods.SetConsoleCtrlHandler(_ctrlHandler, true);
        }

        private static void Shutdown()
        {
            lock (_shutdownLock)
            {
                if (_shuttingDown)
                {
                    return;
                }
                _shuttingDown = true;

                if (_backendProc != null)
                {
                    try
                    {
                        if (!_backendProc.HasExited)
                        {
                            KillProcessTree(_backendProc.Id);
                        }
                    }
                    catch
                    {
                    }
                }

                if (_jobHandle != IntPtr.Zero)
                {
                    try
                    {
                        NativeMethods.CloseHandle(_jobHandle);
                    }
                    catch
                    {
                    }
                    _jobHandle = IntPtr.Zero;
                }

                Log("[SAFEMED] Stopped.");
            }
        }

        private static void KillProcessTree(int pid)
        {
            try
            {
                ProcessStartInfo tk = new ProcessStartInfo();
                tk.FileName = "taskkill";
                tk.Arguments = string.Format("/F /T /PID {0}", pid);
                tk.UseShellExecute = false;
                tk.CreateNoWindow = true;
                tk.RedirectStandardOutput = true;
                tk.RedirectStandardError = true;
                using (Process p = Process.Start(tk))
                {
                    if (p != null)
                    {
                        p.WaitForExit(4000);
                    }
                }
            }
            catch
            {
                try
                {
                    if (_backendProc != null && !_backendProc.HasExited)
                    {
                        _backendProc.Kill();
                    }
                }
                catch
                {
                }
            }
        }

        private static bool WaitForBackend(string healthUrl, int timeoutSeconds)
        {
            Stopwatch sw = Stopwatch.StartNew();
            long lastLogMs = 0;

            while (sw.Elapsed.TotalSeconds < timeoutSeconds)
            {
                if (_shuttingDown)
                {
                    return false;
                }
                if (_backendProc != null && _backendProc.HasExited)
                {
                    return false;
                }

                if (IsHealthOk(healthUrl, 10000))
                {
                    return true;
                }

                long elapsedMs = sw.ElapsedMilliseconds;
                if (elapsedMs - lastLogMs >= 5000)
                {
                    Log(string.Format("[SAFEMED] Loading clinical literature index... ({0}s)", elapsedMs / 1000));
                    lastLogMs = elapsedMs;
                }

                Thread.Sleep(1000);
            }

            return false;
        }

        private static bool IsHealthOk(string url, int timeoutMs)
        {
            try
            {
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
                req.Method = "GET";
                req.UserAgent = "SAFEMED-Launcher";
                req.Timeout = timeoutMs;
                req.ReadWriteTimeout = timeoutMs;
                req.Proxy = null;
                using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                {
                    return resp.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }

        private static void OpenBrowser(string url)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(url);
                psi.UseShellExecute = true;
                Process.Start(psi);
            }
            catch (Exception ex)
            {
                Log("[SAFEMED] Could not open browser automatically: " + ex.Message);
            }
        }

        private static void WaitBeforeExitOnError()
        {
            try
            {
                if (!Console.IsInputRedirected)
                {
                    Log("");
                    Log("Press any key to close this window...");
                    Console.ReadKey(true);
                }
            }
            catch
            {
            }
        }
    }
}
