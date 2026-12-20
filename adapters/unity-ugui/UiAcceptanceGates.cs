// Drop-in Unity Editor NUnit UI Acceptance Gate Template (Zero business coupling).
// Copy into your Unity project's `Assets/Tests/Editor/UiAcceptanceGates.cs` (Editor NUnit assembly referencing `Unity.TextMeshPro`),
// configure `PrefabRoots` / `EffectRoots`, and set replication flags (`BanSpritelessOpaquePlates`, `BanDuplicateSiblingActionSprites`) to `true` when applicable.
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

        // Replication-mode gate: set true when the project replicates an original UI that has real art baselines.
        // Generic green-field projects may keep this false (sprite-less colored bars are legitimate there).
        private static readonly bool BanSpritelessOpaquePlates = false;

        [Test]
        public void R1_SpritelessOpaquePlates_BannedAsPanelChrome()
        {
            if (!BanSpritelessOpaquePlates) Assert.Ignore("Enable BanSpritelessOpaquePlates for replication-mode projects.");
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
                    if (img.sprite != null) continue;
                    if (img.color.a < 0.02f) continue;
                    if (img.GetComponent<Selectable>() != null) continue;
                    string n = img.transform.name;
                    if (n.IndexOf("Dim", StringComparison.OrdinalIgnoreCase) >= 0 ||
                        n.IndexOf("Mask", StringComparison.OrdinalIgnoreCase) >= 0 ||
                        n.IndexOf("Blocker", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                    var rt = img.rectTransform;
                    float plateArea = rt.rect.width * rt.rect.height;
                    if (plateArea >= 40000f) // >= ~200x200px plate standing in for original chrome
                        issues.Add($"{path} :: {AnimationUtility.CalculateTransformPath(rt, prefab.transform)} ({rt.rect.width:F0}x{rt.rect.height:F0} {img.color})");
                }
            }
            Assert.IsEmpty(issues, "Opaque sprite-less plates >= ~200x200 used as panel chrome/backgrounds are banned in replication mode — use original atlas slices:\n" + string.Join("\n", issues));
        }

        // Replication-mode gate: set true when sibling skill/action slots must display distinct hero/item icons.
        private static readonly bool BanDuplicateSiblingActionSprites = false;

        [Test]
        public void R1_SiblingActionSlots_MustNotShareDuplicatePlaceholderSprite()
        {
            if (!BanDuplicateSiblingActionSprites) Assert.Ignore("Enable BanDuplicateSiblingActionSprites for replication-mode projects.");
            var roots = ExistingFolders(PrefabRoots);
            if (roots.Length == 0) Assert.Ignore("No configured UI prefab folders found yet.");

            var issues = new List<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                var slotGroups = new Dictionary<Transform, List<(string slotName, Sprite sprite)>>();
                foreach (var btn in prefab.GetComponentsInChildren<Button>(true))
                {
                    string bn = btn.name;
                    if (bn.IndexOf("Skill", StringComparison.OrdinalIgnoreCase) < 0 &&
                        bn.IndexOf("Action", StringComparison.OrdinalIgnoreCase) < 0) continue;
                    var icon = btn.GetComponentsInChildren<Image>(true)
                        .FirstOrDefault(i => i.gameObject != btn.gameObject &&
                                             i.name.IndexOf("Icon", StringComparison.OrdinalIgnoreCase) >= 0 &&
                                             i.sprite != null);
                    if (icon == null || btn.transform.parent == null) continue;
                    if (!slotGroups.TryGetValue(btn.transform.parent, out var list))
                        slotGroups[btn.transform.parent] = list = new List<(string, Sprite)>();
                    list.Add((bn, icon.sprite));
                }
                foreach (var kv in slotGroups)
                {
                    if (kv.Value.Count < 2) continue;
                    var dups = kv.Value.GroupBy(x => x.sprite).Where(g => g.Count() > 1);
                    foreach (var g in dups)
                        issues.Add($"{path} :: parent={kv.Key.name} duplicate sprite '{g.Key.name}' on [{string.Join(", ", g.Select(x => x.slotName))}]");
                }
            }
            Assert.IsEmpty(issues, "Sibling skill/action slots must not reuse duplicate placeholder icons in replication mode:\n" + string.Join("\n", issues));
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
