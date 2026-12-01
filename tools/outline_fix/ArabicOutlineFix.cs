using System;
using System.Collections.Generic;
using System.Reflection;
using TMPro;
using UnityEngine;

[assembly: AssemblyVersion("1.0.0.0")]

public static class ArabicOutlineFix
{
    private static readonly Color OutlineColor = new Color(1f, 0.55f, 0.72f, 1f);
    private static readonly Color HistoryColor = new Color(0.28f, 0.10f, 0.20f, 1f);
    // Settings labels sit on a light pink/white background — white text is invisible.
    // Match the dark pink used by the rest of the interface (#E83E8C).
    private static readonly Color SettingsColor = new Color(232f / 255f, 62f / 255f, 140f / 255f, 1f);
    private static readonly Color ToggleOffColor = new Color(0.22f, 0.22f, 0.22f, 1f);
    private const float OutlineWidth = 0.18f;
    private const float WordOutlinePixels = 1.5f;
    private const float WordOutlineFeatherPixels = 2.5f;
    private static TextMeshProUGUI dialogueNameText;
    private static float dialogueNameBaseline;
    private static float dialogueNameFontSize;
    private static readonly HashSet<int> processedSettings = new HashSet<int>();
    private static bool settingsApplied;
    public static void ApplyDialogue(TextMeshProUGUI text)
    {
        if (IsArabic(text))
        {
            ConfigureDialogue(text);
        }
    }

    public static void ApplyDialogueName(TextMeshProUGUI text)
    {
        if (IsArabic(text))
        {
            if (dialogueNameText != text)
            {
                dialogueNameText = text;
                dialogueNameBaseline = text.rectTransform.anchoredPosition.y;
                dialogueNameFontSize = text.fontSize;
            }
            string playerName = Renpy.CurrentContext.GetVariableString("player");
            bool isPlayerName = !string.IsNullOrEmpty(playerName) && text.text == playerName;
            if (isPlayerName)
            {
                text.enableAutoSizing = true;
                text.fontSizeMin = 14f;
                text.fontSizeMax = Mathf.Min(dialogueNameFontSize, 24f);
            }
            else
            {
                text.enableAutoSizing = false;
                text.fontSize = dialogueNameFontSize;
            }
            Vector2 position = text.rectTransform.anchoredPosition;
            position.y = dialogueNameBaseline + (isPlayerName ? 3f : (text.text == "ﺎﻜﻴﻧﻮﻣ" ? 2f : 5f));
            text.rectTransform.anchoredPosition = position;
            text.color = Color.white;
            text.faceColor = Color.white;
            text.outlineColor = OutlineColor;
            text.outlineWidth = 0.08f;
            // Use a per-instance material so we never mutate the shared material
            // that settings / other UI elements also reference.
            Material material = text.fontMaterial;
            if (material == null)
            {
                return;
            }
            material.EnableKeyword("OUTLINE_ON");
            material.SetFloat("_OutlineWidth", 0.08f);
            material.SetFloat("_OutlineSoftness", 0.0f);
            material.SetColor("_OutlineColor", OutlineColor);
            material.SetColor("_FaceColor", Color.white);
            text.SetMaterialDirty();
        }
    }

    public static bool ShouldShowImmediately(string value)
    {
        if (value == null)
        {
            return false;
        }
        foreach (char character in value)
        {
            if (IsArabicCharacter(character))
            {
                return true;
            }
        }
        return false;
    }

    public static bool TryShowDialogueImmediately(object target, string newText, float autoForwardTime)
    {
        if (!ShouldShowImmediately(newText))
        {
            return false;
        }
        Type type = target.GetType();
        TextMeshProUGUI text = (TextMeshProUGUI)type.GetField("text").GetValue(target);
        text.maxVisibleCharacters = int.MaxValue;
        text.SetText(newText);
        text.ForceMeshUpdate();
        Type textFlow = Type.GetType("DDLCArabic.TextFlow, ArabicShaper", true);
        object wrapped = textFlow.GetMethod("Rewrap").Invoke(null, new object[] { text, newText });
        type.GetField("t2", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).SetValue(target, wrapped);
        type.GetProperty("AutoForwardTime").SetValue(target, autoForwardTime, null);
        // SetTextImmediate completes the line, but unlike StartText it does not
        // clear state left by the previous line. Without this reset CanProceed
        // stays true and every following Arabic line advances without input.
        SetPrivateField(target, "n", -1);
        SetPrivateField(target, "m_CanProceed", false);
        SetPrivateField(target, "m_Waiting", false);
        SetPrivateField(target, "lineComplete", false);
        type.GetMethod("SetTextImmediate").Invoke(target, new[] { wrapped });
        // The Arabic line is already fully visible, so mark it proceedable just
        // as TextTypewriterEffect.Update would on the next frame. Input is still
        // required unless the player explicitly enables auto-forward or skip.
        SetPrivateField(target, "m_CanProceed", true);
        SetPrivateField(target, "m_Waiting", false);
        return true;
    }

    private static void ConfigureDialogue(TextMeshProUGUI text)
    {
        text.color = Color.white;
        text.faceColor = Color.white;
        text.outlineColor = Color.white;
        text.outlineWidth = 0.0f;
        // Per-instance material — do NOT touch the shared material.
        Material material = text.fontMaterial;
        if (material == null)
        {
            return;
        }
        material.DisableKeyword("OUTLINE_ON");
        material.SetFloat("_OutlineWidth", 0.0f);
        material.SetFloat("_OutlineSoftness", 0.0f);
        material.SetColor("_OutlineColor", Color.white);
        material.SetColor("_FaceColor", Color.white);
        text.SetMaterialDirty();
    }

    public static bool ApplyWordState(TextMeshProUGUI text, bool highlighted)
    {
        if (!IsArabic(text))
        {
            return false;
        }
        // Keep the Arabic font atlas and the black letter faces. The stock
        // highlightMaterial belongs to another atlas and fragments RTL glyphs.
        // Two small UI outline layers make a clear pink edge with a softer
        // outer fringe, without shader padding that can move or cover glyphs.
        text.color = Color.black;
        text.faceColor = Color.black;
        text.outlineColor = OutlineColor;
        text.outlineWidth = 0.0f;
        Material material = text.fontMaterial;
        if (material != null)
        {
            material.DisableKeyword("OUTLINE_ON");
            material.SetFloat("_OutlineWidth", 0.0f);
            material.SetFloat("_OutlineSoftness", 0.0f);
            material.SetColor("_OutlineColor", OutlineColor);
            material.SetFloat("_FaceDilate", 0.0f);
            material.DisableKeyword("UNDERLAY_ON");
            material.SetFloat("_UnderlayDilate", 0.0f);
            material.SetColor("_FaceColor", Color.black);
        }
        UnityEngine.UI.Outline[] outlines = text.GetComponents<UnityEngine.UI.Outline>();
        while (outlines.Length < 2)
        {
            text.gameObject.AddComponent<UnityEngine.UI.Outline>();
            outlines = text.GetComponents<UnityEngine.UI.Outline>();
        }
        outlines[0].effectColor = OutlineColor;
        outlines[0].effectDistance = new Vector2(WordOutlinePixels, WordOutlinePixels);
        outlines[1].effectColor = new Color(OutlineColor.r, OutlineColor.g, OutlineColor.b, 0.30f);
        outlines[1].effectDistance = new Vector2(WordOutlineFeatherPixels, WordOutlineFeatherPixels);
        foreach (UnityEngine.UI.Outline outline in outlines)
        {
            outline.useGraphicAlpha = true;
            outline.enabled = highlighted;
        }
        text.SetMaterialDirty();
        text.SetVerticesDirty();
        return true;
    }

    public static void RefreshToggleText(RenpyToggleButtonUI toggle)
    {
        TextMeshProUGUI text = toggle.textObject;
        if (!IsArabic(text))
        {
            return;
        }
        // The stock idle colour is dark pink and looks enabled in Arabic UI.
        // Use neutral grey for off and the usual bright pink for on.
        Color face = toggle.isOn ? SettingsColor : ToggleOffColor;
        text.color = face;
        text.faceColor = face;
        text.outlineWidth = 0.0f;
        Material material = text.fontMaterial;
        if (material == null)
        {
            return;
        }
        material.DisableKeyword("OUTLINE_ON");
        material.SetFloat("_OutlineWidth", 0.0f);
        material.SetFloat("_OutlineSoftness", 0.0f);
        material.SetColor("_FaceColor", face);
        text.SetMaterialDirty();
    }

    public static void ApplySettings(RenpyPreferencesMenuUI menu)
    {
        // Only run once per menu open; skip if already applied to this instance.
        int id = menu.GetInstanceID();
        if (settingsApplied && processedSettings.Contains(id))
        {
            return;
        }
        processedSettings.Add(id);
        settingsApplied = true;
        foreach (TextMeshProUGUI text in menu.GetComponentsInChildren<TextMeshProUGUI>(true))
        {
            if (IsArabic(text))
            {
                Configure(text, true);
            }
        }
    }

    /// <summary>Called when the settings menu is closed so we re-apply on next open.</summary>
    public static void ResetSettings()
    {
        settingsApplied = false;
        processedSettings.Clear();
    }

    public static void ApplyHistory(RenpyHistoryMenuUI menu)
    {
        RenpyOutlinesUI controller = menu.HistoryText.GetComponent<RenpyOutlinesUI>();
        if (controller != null)
        {
            ResetInteractiveOutlines(controller);
        }
        menu.HistoryText.alignment = TextAlignmentOptions.TopRight;
        foreach (TextMeshProUGUI text in menu.HistoryText.transform.parent.GetComponentsInChildren<TextMeshProUGUI>(true))
        {
            if (!IsArabic(text))
            {
                continue;
            }
            text.color = HistoryColor;
            text.faceColor = HistoryColor;
            text.outlineWidth = 0.0f;
            // Per-instance material — avoid corrupting the shared material.
            Material material = text.fontMaterial;
            if (material != null)
            {
                material.DisableKeyword("OUTLINE_ON");
                material.SetFloat("_OutlineWidth", 0.0f);
                material.SetColor("_FaceColor", HistoryColor);
            }
            text.SetMaterialDirty();
        }
    }

    public static bool TryApplyInteractive(TextMeshProUGUI text)
    {
        if (!IsArabic(text))
        {
            return false;
        }
        RenpyHistoryMenuUI history = text.GetComponentInParent<RenpyHistoryMenuUI>();
        if (history != null)
        {
            ApplyHistory(history);
            return true;
        }
        RenpyOutlinesUI controller = text.GetComponentInParent<RenpyOutlinesUI>();
        if (controller != null)
        {
            ResetInteractiveOutlines(controller);
        }
        Configure(text, false);
        return true;
    }

    private static void SetPrivateField(object target, string name, object value)
    {
        target.GetType().GetField(name, System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public).SetValue(target, value);
    }

    private static void ResetInteractiveOutlines(RenpyOutlinesUI controller)
    {
        const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic;
        Type type = controller.GetType();
        List<RectTransform> rects = (List<RectTransform>)type.GetField(
            "outlineRectTransforms", flags).GetValue(controller);
        List<TextMeshProUGUI> texts = (List<TextMeshProUGUI>)type.GetField(
            "outlineTexts", flags).GetValue(controller);

        // ResetStructure restores the original hierarchy and destroys only the
        // first clone. Destroy every additional clone first so hover/selection
        // cannot leave stale pink glyphs over the Arabic word.
        int preserved = rects.Count > 0 ? 1 : 0;
        for (int i = rects.Count - 1; i >= preserved; i--)
        {
            if (rects[i] != null)
            {
                UnityEngine.Object.Destroy(rects[i].gameObject);
            }
        }
        for (int i = texts.Count - 1; i >= Math.Max(preserved, rects.Count); i--)
        {
            if (texts[i] != null)
            {
                UnityEngine.Object.Destroy(texts[i].gameObject);
            }
        }
        if (rects.Count > 0)
        {
            controller.ResetStructure();
        }
        else
        {
            texts.Clear();
            SetPrivateField(controller, "m_LastUpdatedStringHash", 0u);
            SetPrivateField(controller, "m_LastTteT2Hash", 0u);
        }

    }

    private static void Configure(TextMeshProUGUI text, bool settings)
    {
        // Settings sit on a light background and always use the dark pink UI
        // colour. Interactive words keep the idle/hover colour selected by the
        // game; only their broken outline rendering is replaced here.
        Color face = settings ? SettingsColor : text.color;
        text.color = face;
        text.faceColor = face;
        text.outlineColor = OutlineColor;
        text.outlineWidth = 0.0f;
        // Per-instance material — avoid corrupting the shared material that
        // dialogue and other UI elements also reference.
        Material material = text.fontMaterial;
        if (material == null)
        {
            return;
        }
        material.DisableKeyword("OUTLINE_ON");
        material.SetFloat("_OutlineWidth", 0.0f);
        material.SetFloat("_OutlineSoftness", 0.0f);
        material.SetColor("_OutlineColor", OutlineColor);
        material.SetColor("_FaceColor", face);
        text.SetMaterialDirty();
    }

    private static bool IsArabic(TextMeshProUGUI text)
    {
        if (text == null)
        {
            return false;
        }
        if (text.text != null)
        {
            foreach (char character in text.text)
            {
                if (IsArabicCharacter(character))
                {
                    return true;
                }
            }
        }
        TMP_TextInfo info = text.textInfo;
        if (info != null)
        {
            for (int i = 0; i < info.characterCount && i < info.characterInfo.Length; i++)
            {
                if (IsArabicCharacter(info.characterInfo[i].character))
                {
                    return true;
                }
            }
        }
        return false;
    }

    private static bool IsArabicCharacter(char character)
    {
        return (character >= '\u0600' && character <= '\u06ff') ||
            (character >= '\ufb50' && character <= '\ufeff');
    }
}
