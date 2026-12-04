using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Threading;

internal static class GuideAutoStart
{
    private static readonly string GamePath = (Environment.GetEnvironmentVariable("FO76_DIR")
      ?? @"C:\Program Files (x86)\Steam\steamapps\common\Fallout76") + @"\Fallout76.exe";

    private static HashSet<int> MatchingProcesses(string path)
    {
        var ids = new HashSet<int>();
        foreach (Process process in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(path)))
        {
            using (process)
            {
                try
                {
                    if (String.Equals(process.MainModule.FileName, path, StringComparison.OrdinalIgnoreCase))
                        ids.Add(process.Id);
                }
                catch (InvalidOperationException) {}
                catch (System.ComponentModel.Win32Exception) {}
                catch (NotSupportedException) {}
            }
        }
        return ids;
    }

    private static bool GuideIsRunning()
    {
        using (var probe = new Mutex(false, @"Local\AppalachiaGuide.Instance"))
        {
            bool available;
            try { available = probe.WaitOne(0); }
            catch (AbandonedMutexException) { available = true; }
            if (available) probe.ReleaseMutex();
            return !available;
        }
    }

    private static bool StartGuide(string shortcut)
    {
        if (GuideIsRunning()) return false;
        if (!File.Exists(shortcut)) throw new FileNotFoundException("Appalachia Guide shortcut was not found", shortcut);
        using (Process.Start(new ProcessStartInfo(shortcut) { UseShellExecute = true })) {}
        return true;
    }

    private static void Log(string file, string result)
    {
        try
        {
            if (File.Exists(file) && new FileInfo(file).Length >= 65536)
                File.WriteAllText(file, "");
            File.AppendAllText(file, DateTimeOffset.Now.ToString("yyyy-MM-dd HH:mm:ss zzz") + " " + result + Environment.NewLine);
        }
        catch (IOException) {}
        catch (UnauthorizedAccessException) {}
    }

    private static int VerifyChain(string runningProgram, string testShortcut)
    {
        if (MatchingProcesses(Path.GetFullPath(runningProgram)).Count == 0) return 1;
        return StartGuide(testShortcut) ? 0 : 2;
    }

    private static int Main(string[] args)
    {
        if (args.Length == 3 && args[0] == "--verify-chain") return VerifyChain(args[1], args[2]);
        if (args.Length == 3 && args[0] == "--verify")
        {
            var path = Path.GetFullPath(args[1]);
            var actual = MatchingProcesses(path);
            var rejected = MatchingProcesses(Path.Combine(Path.GetTempPath(), Path.GetFileName(path)));
            bool ok = actual.Count > 0 && rejected.Count == 0;
            File.WriteAllText(args[2], ok ? "OK: exact-path process detection, nonmatching path rejected." : "FAIL: process detection.");
            return ok ? 0 : 1;
        }

        string shortcut = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "Appalachia Guide.lnk");
        string logFile = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Appalachia Guide AutoStart.log");
        bool first;
        using (var instance = new Mutex(true, @"Local\AppalachiaGuide.AutoStart", out first))
        {
            if (!first) return 0;
            var handled = new HashSet<int>();
            while (true)
            {
                var current = MatchingProcesses(GamePath);
                handled.IntersectWith(current);
                bool hasNewProcess = false;
                foreach (int id in current)
                    if (handled.Add(id)) hasNewProcess = true;
                if (hasNewProcess)
                {
                    try
                    {
                        if (StartGuide(shortcut))
                        {
                            Log(logFile, "Fallout 76 detected. Guide shortcut opened.");
                            for (int attempt = 0; attempt < 8 && !GuideIsRunning(); attempt++)
                                Thread.Sleep(500);
                            Log(logFile, GuideIsRunning() ? "Guide startup confirmed." : "Guide window could not be confirmed.");
                        }
                        else Log(logFile, "Fallout 76 detected. Guide is already running.");
                    }
                    catch (FileNotFoundException)
                    {
                        Log(logFile, "Fallout 76 detected. Desktop guide shortcut is missing.");
                    }
                    catch (System.ComponentModel.Win32Exception failure)
                    {
                        Log(logFile, "Unable to open the guide shortcut. Windows error " + failure.NativeErrorCode);
                        handled.Clear();
                        Thread.Sleep(15000);
                    }
                }
                Thread.Sleep(3000);
            }
        }
    }
}

