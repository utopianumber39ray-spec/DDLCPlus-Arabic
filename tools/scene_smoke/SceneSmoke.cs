using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using UnityEngine;

[assembly: AssemblyVersion("1.0.0.0")]

// Test-only runner. This assembly is injected into a disposable copy of the
// game, never into the release candidate. It opens every Ren'Py label, lets it
// render, and records managed errors/exceptions attributed to that label.
public sealed class ArabicSceneSmokeBehaviour : MonoBehaviour
{
    private void Update()
    {
        ArabicSceneSmoke.DriverUpdate();
    }
}

public static class ArabicSceneSmoke
{
    private const float WarmupSeconds = 2.0f;
    private const float SecondsPerLabel = 3.0f;
    private static readonly List<string> labels = new List<string>();
    private static readonly HashSet<string> resourceOnly = new HashSet<string>();
    private static StreamWriter writer;
    private static RenpyMainBase main;
    private static string outputPath;
    private static string currentLabel;
    private static int index;
    private static float startedAt;
    private static float labelStartedAt;
    private static int currentErrors;
    private static int currentExceptions;
    private static int totalErrors;
    private static int totalExceptions;
    private static int passed;
    private static bool subscribed;
    private static bool done;

    public static void Tick(RenpyMainBase instance)
    {
        if (done || writer != null)
        {
            return;
        }
        try
        {
            Initialize(instance);
        }
        catch (Exception exception)
        {
            FailRunner(exception);
        }
    }

    public static void DriverUpdate()
    {
        if (done || writer == null)
        {
            return;
        }
        try
        {
            if (Time.unscaledTime - startedAt < WarmupSeconds)
            {
                return;
            }
            if (currentLabel != null)
            {
                if (Time.unscaledTime - labelStartedAt < SecondsPerLabel)
                {
                    return;
                }
                FinishLabel();
                return;
            }
            if (index >= labels.Count)
            {
                FinishRun();
                return;
            }
            StartLabel(labels[index++]);
        }
        catch (Exception exception)
        {
            FailRunner(exception);
        }
    }

    private static bool Initialize(RenpyMainBase instance)
    {
        if (instance == null || !RenpyMainBase.Initialised)
        {
            return false;
        }
        // GetExecutionContext requires scriptExecution to have been created.
        if (instance.GetExecutionContext() == null)
        {
            return false;
        }
        main = instance;
        RenpyMainBase.MonkeyTestActive = true;
        string labelsPath = Environment.GetEnvironmentVariable("SCENE_SMOKE_LABELS");
        if (string.IsNullOrEmpty(labelsPath))
        {
            labelsPath = Path.Combine(Environment.CurrentDirectory, "scene-smoke-labels.txt");
        }
        outputPath = Environment.GetEnvironmentVariable("SCENE_SMOKE_OUTPUT");
        if (string.IsNullOrEmpty(outputPath))
        {
            outputPath = Path.Combine(Environment.CurrentDirectory, "scene-smoke-results.jsonl");
        }
        writer = new StreamWriter(outputPath, false, new UTF8Encoding(false));
        writer.AutoFlush = true;
        Application.logMessageReceived += OnLogMessage;
        subscribed = true;
        foreach (string raw in File.ReadAllLines(labelsPath))
        {
            string entry = raw.Trim();
            if (entry.Length == 0 || entry.StartsWith("#", StringComparison.Ordinal))
            {
                continue;
            }
            string[] parts = entry.Split(new[] { '|' });
            labels.Add(parts[0]);
            if (parts.Length > 1 && parts[1] == "resource")
            {
                resourceOnly.Add(parts[0]);
            }
        }
        if (labels.Count == 0)
        {
            throw new InvalidDataException("No scene labels supplied");
        }
        startedAt = Time.unscaledTime;
        Write("RUN", null, "labels=" + labels.Count);
        GameObject runner = new GameObject("ArabicSceneSmokeRunner (test only)");
        runner.AddComponent<ArabicSceneSmokeBehaviour>();
        UnityEngine.Object.DontDestroyOnLoad(runner);
        return true;
    }

    private static void StartLabel(string label)
    {
        currentLabel = label;
        currentErrors = 0;
        currentExceptions = 0;
        labelStartedAt = Time.unscaledTime;
        bool loadOnly = resourceOnly.Contains(label);
        Write("START", label, loadOnly ? "resource" : "execute");
        try
        {
            if (main == null)
            {
                main = UnityEngine.Object.FindObjectOfType<RenpyMainBase>();
            }
            main.StopExecution();
            if (main.musicSource != null)
            {
                main.musicSource.OnStop(0.0f, true);
            }
            if (main.musicPoemSource != null)
            {
                main.musicPoemSource.OnStop(0.0f, true);
            }
            if (loadOnly)
            {
                Renpy.Resources.ChangeLabelSync(label);
            }
            else
            {
                main.HardJump(label);
            }
        }
        catch (Exception exception)
        {
            currentExceptions++;
            Write("JUMP_EXCEPTION", label, exception.ToString());
        }
    }

    private static void FinishLabel()
    {
        bool ok = currentErrors == 0 && currentExceptions == 0;
        totalErrors += currentErrors;
        totalExceptions += currentExceptions;
        if (ok)
        {
            passed++;
        }
        Write(ok ? "PASS" : "FAIL", currentLabel,
            "errors=" + currentErrors + " exceptions=" + currentExceptions);
        currentLabel = null;
    }

    private static void FinishRun()
    {
        done = true;
        Write("DONE", null, "passed=" + passed + " failed=" + (labels.Count - passed) +
            " errors=" + totalErrors + " exceptions=" + totalExceptions);
        if (subscribed)
        {
            Application.logMessageReceived -= OnLogMessage;
            subscribed = false;
        }
        writer.Dispose();
    }

    private static void FailRunner(Exception exception)
    {
        try
        {
            if (writer != null)
            {
                Write("RUNNER_EXCEPTION", currentLabel, exception.ToString());
                writer.Dispose();
            }
            else
            {
                Debug.LogError("SCENE_SMOKE_RUNNER " + exception);
            }
        }
        catch
        {
            // Preserve the original failure without throwing from Update again.
        }
        done = true;
    }

    private static void OnLogMessage(string condition, string stackTrace, LogType type)
    {
        if (currentLabel == null)
        {
            return;
        }
        if (type == LogType.Error)
        {
            currentErrors++;
            Write("ERROR", currentLabel, condition + "\n" + stackTrace);
        }
        else if (type == LogType.Exception || type == LogType.Assert)
        {
            currentExceptions++;
            Write("EXCEPTION", currentLabel, condition + "\n" + stackTrace);
        }
    }

    private static void Write(string eventName, string label, string detail)
    {
        writer.WriteLine("{\"event\":\"" + Escape(eventName) + "\",\"label\":\"" +
            Escape(label ?? string.Empty) + "\",\"detail\":\"" + Escape(detail ?? string.Empty) + "\"}");
    }

    private static string Escape(string value)
    {
        StringBuilder result = new StringBuilder(value.Length);
        foreach (char character in value)
        {
            switch (character)
            {
                case '\\': result.Append("\\\\"); break;
                case '"': result.Append("\\\""); break;
                case '\n': result.Append("\\n"); break;
                case '\r': result.Append("\\r"); break;
                case '\t': result.Append("\\t"); break;
                default:
                    if (character < ' ')
                    {
                        result.Append("\\u").Append(((int)character).ToString("x4"));
                    }
                    else
                    {
                        result.Append(character);
                    }
                    break;
            }
        }
        return result.ToString();
    }
}
