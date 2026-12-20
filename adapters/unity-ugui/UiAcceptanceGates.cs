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
        private const float RefCanvasWidth = 1920f;
        private const float RefCanvasHeight = 1080f;

        private static string[] ExistingFolders(string[] candidates) =>
            candidates.Where(AssetDatabase.IsValidFolder).ToArray();

        /// <summary>
        /// Instantiate a UI prefab under a temporary 1920x1080 reference Canvas and force layout rebuild
        /// so stretch-anchored RectTransforms report real projected sizes instead of uninstantiated 0x0 rects.
        /// Always cleans up the temporary Canvas inside finally.
        /// </summary>
        private static void InspectInReferenceCanvas(GameObject prefab, Action<GameObject, Rect> inspect)
        {
            var canvasGo = new GameObject("__UiAcceptanceGateCanvas", typeof(RectTransform), typeof(Canvas));
            try
            {
                canvasGo.hideFlags = HideFlags.HideAndDontSave;
                var canvas = canvasGo.GetComponent<Canvas>();
                canvas.renderMode = RenderMode.ScreenSpaceOverlay;
                var canvasRt = canvasGo.GetComponent<RectTransform>();
                canvasRt.anchorMin = Vector2.zero;
                canvasRt.anchorMax = Vector2.zero;
                canvasRt.pivot = Vector2.zero;
                canvasRt.position = Vector3.zero;
                canvasRt.sizeDelta = new Vector2(RefCanvasWidth, RefCanvasHeight);

                var instance = PrefabUtility.InstantiatePrefab(prefab, canvasGo.transform) as GameObject;
                if (instance == null)
                    instance = UnityEngine.Object.Instantiate(prefab, canvasGo.transform);
                instance.hideFlags = HideFlags.HideAndDontSave;

                Canvas.ForceUpdateCanvases();
                if (instance.transform is RectTransform instRt)
                    LayoutRebuilder.ForceRebuildLayoutImmediate(instRt);

                var canvasCorners = new Vector3[4];
                canvasRt.GetWorldCorners(canvasCorners);
                var canvasRect = Rect.MinMaxRect(
                    Mathf.Min(canvasCorners[0].x, canvasCorners[2].x),
                    Mathf.Min(canvasCorners[0].y, canvasCorners[2].y),
                    Mathf.Max(canvasCorners[0].x, canvasCorners[2].x),
                    Mathf.Max(canvasCorners[0].y, canvasCorners[2].y)
                );
                inspect(instance, canvasRect);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(canvasGo);
            }
        }

        private static (float width, float height, float area, float canvasCoverage) MeasureClampedCanvasProjection(RectTransform rt, Rect canvasRect)
        {
            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            float minX = Mathf.Min(Mathf.Min(corners[0].x, corners[1].x), Mathf.Min(corners[2].x, corners[3].x));
            float maxX = Mathf.Max(Mathf.Max(corners[0].x, corners[1].x), Mathf.Max(corners[2].x, corners[3].x));
            float minY = Mathf.Min(Mathf.Min(corners[0].y, corners[1].y), Mathf.Min(corners[2].y, corners[3].y));
            float maxY = Mathf.Max(Mathf.Max(corners[0].y, corners[1].y), Mathf.Max(corners[2].y, corners[3].y));
            float cMinX = Mathf.Clamp(minX, canvasRect.xMin, canvasRect.xMax);
            float cMaxX = Mathf.Clamp(maxX, canvasRect.xMin, canvasRect.xMax);
            float cMinY = Mathf.Clamp(minY, canvasRect.yMin, canvasRect.yMax);
            float cMaxY = Mathf.Clamp(maxY, canvasRect.yMin, canvasRect.yMax);
            float w = Mathf.Max(0f, cMaxX - cMinX);
            float h = Mathf.Max(0f, cMaxY - cMinY);
            float area = w * h;
            float canvasArea = Mathf.Max(1f, canvasRect.width * canvasRect.height);
            return (w, h, area, area / canvasArea);
        }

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
            int checkedPrefabs = 0;
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                checkedPrefabs++;
                InspectInReferenceCanvas(prefab, (instance, canvasRect) =>
                {
                    foreach (var img in instance.GetComponentsInChildren<Image>(true))
                    {
                        if (img.sprite != null) continue;
                        if (img.color.a < 0.02f) continue;
                        if (img.GetComponent<Selectable>() != null) continue;
                        string n = img.transform.name;
                        if (n.IndexOf("Dim", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            n.IndexOf("Mask", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            n.IndexOf("Blocker", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                        var rt = img.rectTransform;
                        var proj = MeasureClampedCanvasProjection(rt, canvasRect);
                        if (proj.area >= 40000f) // >= ~200x200px projected plate standing in for original chrome
                            issues.Add($"{path} :: {AnimationUtility.CalculateTransformPath(rt, instance.transform)} ({proj.width:F0}x{proj.height:F0} area={proj.area:F0} {img.color})");
                    }
                });
            }
            if (checkedPrefabs == 0) Assert.Inconclusive("No UI prefabs found under configured PrefabRoots.");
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
                        // searchFallbacks: true, tryAddCharacter: false (read-only check; never dirty font assets in EditMode tests)
                        if (!tmp.font.HasCharacter(c, true, false))
                        {
                            issues.Add($"[MissingGlyph '{c}' U+{(int)c:X4}] {path} :: {tmp.name}");
                            break;
                        }
                    }
                }
            }
            Assert.IsEmpty(issues, "TMP missing font or CJK/Unicode glyphs (causes tofu boxes):\n" + string.Join("\n", issues));
        }

        private static (float effectiveAlpha, bool blocksRaycasts) MeasureEffectiveGraphicVisibility(Graphic g)
        {
            float alpha = g.color.a;
            Transform cur = g.transform;
            while (cur != null)
            {
                var cg = cur.GetComponent<CanvasGroup>();
                if (cg != null)
                {
                    if (!cg.blocksRaycasts)
                        return (alpha, false);
                    alpha *= cg.alpha;
                    if (cg.ignoreParentGroups)
                        break;
                }
                cur = cur.parent;
            }
            return (alpha, true);
        }

        [Test]
        public void R1_NoInvisibleFullStretchRaycastBlockers()
        {
            var roots = ExistingFolders(PrefabRoots);
            if (roots.Length == 0) Assert.Ignore("No configured UI prefab folders found yet.");

            var issues = new List<string>();
            int checkedPrefabs = 0;
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                checkedPrefabs++;
                InspectInReferenceCanvas(prefab, (instance, canvasRect) =>
                {
                    foreach (var g in instance.GetComponentsInChildren<Graphic>(true))
                    {
                        if (!g.raycastTarget) continue;
                        var vis = MeasureEffectiveGraphicVisibility(g);
                        if (!vis.blocksRaycasts || vis.effectiveAlpha >= 0.02f) continue;
                        if (g.GetComponent<Selectable>() != null) continue;
                        if (g.name.IndexOf("Dim", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            g.name.IndexOf("Blocker", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                        var rt = g.rectTransform;
                        var proj = MeasureClampedCanvasProjection(rt, canvasRect);
                        // Flag any invisible raycast Graphic covering >= 64% of the 1920x1080 viewport (matches >= 0.8x0.8 real projected coverage)
                        if (proj.canvasCoverage >= 0.64f)
                            issues.Add($"{path} :: {AnimationUtility.CalculateTransformPath(rt, instance.transform)} ({proj.width:F0}x{proj.height:F0} cov={proj.canvasCoverage:P0})");
                    }
                });
            }
            if (checkedPrefabs == 0) Assert.Inconclusive("No UI prefabs found under configured PrefabRoots.");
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
