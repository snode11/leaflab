-- Build as LeafLab.app at the repository root. No model/runtime copies are embedded.
on run
    try
        set bundlePath to POSIX path of (path to me)
        set projectRoot to do shell script "/usr/bin/dirname " & quoted form of (text 1 thru -2 of bundlePath)
        set runtimePath to projectRoot & "/.worktrees/qwen-paired/.venv/bin/python"
        set sourcePath to projectRoot & "/src"
        set workspacePath to (POSIX path of (path to home folder)) & "Library/Application Support/LeafLab"
        do shell script "/usr/bin/env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=" & quoted form of sourcePath & " " & quoted form of runtimePath & " -B -m leaflab.app --workspace " & quoted form of workspacePath & " --legacy-root " & quoted form of projectRoot
    on error
        display dialog "LeafLab could not open. Keep this app at the project root and check the existing Python runtime and free disk space. Nothing was downloaded and no unknown service was stopped." buttons {"OK"} default button "OK" with title "LeafLab"
    end try
end run
