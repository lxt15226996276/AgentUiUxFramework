// Drop-in Unity Editor NUnit UI Acceptance Gate Template (Zero business coupling).
// Copy into your Unity project's `Assets/Tests/Editor/UiAcceptanceGates.cs` and set `PREFAB_ROOTS`.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

namespace AgentUiUx.EditorTests
{
    public sealed class UiAcceptanceGates
    {
        private static readonly string[] PrefabRoots = { "Assets/GameAssets/UI", "Assets/UI" };
        private static readonly string[] EffectRoots = { "Assets/GameAssets/Effects", "Assets/Effects" };

        private static string[] ExistingFolders(string[] candidates) =>
            candidates.Where(AssetDatabase.IsValidFolder).ToArray();

        [Test]
        public void R1_SlicedImages_MustHaveNonZeroBorder()
        {
            var roots = ExistingFolders(PrefabRoots);
            if (roots.Length == 0) Assert.Ignore("No configured UI prefab folders found yet.");

            var issues = new List<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                foreach (var img in prefab.GetComponentsInChildren<Image>(true))
                {
                    if (img.type != Image.Type.Sliced) continue;
                    if (img.sprite == null || img.sprite.border == Vector4.zero)
                        issues.Add($"{path} :: {AnimationUtility.CalculateTransformPath(img.transform, prefab.transform)}");
                }
            }
            Assert.IsEmpty(issues, "Image.Type.Sliced requires a Sprite with nonzero 9-slice border:\n" + string.Join("\n", issues));
        }

        [Test]
        public void R1_UiParticles_MustHaveMainTexture_AndHierarchyScaling()
        {
            var roots = ExistingFolders(PrefabRoots.Concat(EffectRoots).ToArray());
            if (roots.Length == 0) Assert.Ignore("No UI/Effect folders found yet.");

            var issues = new List<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                bool isUiPrefab = path.IndexOf("/UI/", StringComparison.OrdinalIgnoreCase) >= 0;

                foreach (var psr in prefab.GetComponentsInChildren<ParticleSystemRenderer>(true))
                {
                    if (psr.sharedMaterial == null || psr.sharedMaterials.Any(m => m == null || m.mainTexture == null))
                        issues.Add($"[NullTexture] {path} :: {AnimationUtility.CalculateTransformPath(psr.transform, prefab.transform)}");
                }
                if (isUiPrefab)
                {
                    foreach (var ps in prefab.GetComponentsInChildren<ParticleSystem>(true))
                    {
                        if (ps.main.scalingMode != ParticleSystemScalingMode.Hierarchy)
                            issues.Add($"[ScalingMode!=Hierarchy] {path} :: {AnimationUtility.CalculateTransformPath(ps.transform, prefab.transform)}");
                    }
                }
            }
            Assert.IsEmpty(issues, "UI/Effect particle gate violations:\n" + string.Join("\n", issues));
        }

        [Test]
        public void R1_TmpTexts_MustHaveFontAndAllGlyphs()
        {
            var roots = ExistingFolders(PrefabRoots);
            if (roots.Length == 0) Assert.Ignore("No configured UI prefab folders found yet.");

            var issues = new List<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                foreach (var tmp in prefab.GetComponentsInChildren<TMP_Text>(true))
                {
                    if (string.IsNullOrEmpty(tmp.text)) continue;
                    if (tmp.font == null)
                    {
                        issues.Add($"[NullFont] {path} :: {tmp.name}");
                        continue;
                    }
                    foreach (char c in tmp.text)
                    {
                        if (char.IsWhiteSpace(c)) continue;
                        if (!tmp.font.HasCharacter(c, true, true))
                        {
                            issues.Add($"[MissingGlyph '{c}' U+{(int)c:X4}] {path} :: {tmp.name}");
                            break;
                        }
                    }
                }
            }
            Assert.IsEmpty(issues, "TMP missing font or CJK/Unicode glyphs (causes tofu boxes):\n" + string.Join("\n", issues));
        }

        [Test]
        public void R1_NoInvisibleFullStretchRaycastBlockers()
        {
            var roots = ExistingFolders(PrefabRoots);
            if (roots.Length == 0) Assert.Ignore("No configured UI prefab folders found yet.");

            var issues = new List<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                foreach (var g in prefab.GetComponentsInChildren<Graphic>(true))
                {
                    if (!g.raycastTarget || g.color.a >= 0.02f) continue;
                    if (g.GetComponent<Selectable>() != null) continue;
                    if (g.name.IndexOf("Dim", StringComparison.OrdinalIgnoreCase) >= 0 ||
                        g.name.IndexOf("Blocker", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                    var rt = g.rectTransform;
                    bool fullStretch = (rt.anchorMax.x - rt.anchorMin.x) >= 0.8f && (rt.anchorMax.y - rt.anchorMin.y) >= 0.8f;
                    if (fullStretch)
                        issues.Add($"{path} :: {AnimationUtility.CalculateTransformPath(rt, prefab.transform)}");
                }
            }
            Assert.IsEmpty(issues, "Invisible full-screen Graphic with raycastTarget=true blocks player clicks:\n" + string.Join("\n", issues));
        }

        [Test]
        public void R1_Scripts_NoPrivateAgentDirectoryPaths()
        {
            string scriptsRoot = Path.Combine(Application.dataPath, "Scripts");
            if (!Directory.Exists(scriptsRoot)) Assert.Ignore("Assets/Scripts not present.");

            string[] forbidden = { ".gemini", ".codex", ".claude", "antigravity/brain", "antigravity\\brain" };
            var hits = new List<string>();
            foreach (string file in Directory.GetFiles(scriptsRoot, "*.cs", SearchOption.AllDirectories))
            {
                if (string.Equals(Path.GetFileName(file), nameof(UiAcceptanceGates) + ".cs", StringComparison.OrdinalIgnoreCase))
                    continue;
                string lower = File.ReadAllText(file).ToLowerInvariant();
                foreach (string pat in forbidden)
                {
                    if (lower.Contains(pat))
                        hits.Add($"{Path.GetFileName(file)} ({pat})");
                }
            }
            Assert.IsEmpty(hits, "Scripts must not hardcode private AI client directories:\n" + string.Join("\n", hits));
        }
    }
}
