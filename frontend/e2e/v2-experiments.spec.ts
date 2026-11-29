import { expect, test, type Page } from '@playwright/test'

/**
 * V2 实验页（/v2）与首页「离线实验报告与功能状态」的浏览器验收。
 *
 * 覆盖本轮口径整改：
 * 1. Judge 校准必须按元数据如实标注参考标签来源（synthetic_reference → 合成参考标签），
 *    且不能出现「基于人工标注样本」这类过度声明；
 * 2. 样本分母必须同时展示 evaluated_cases 与 metrics.evaluable_cases；
 * 3. Benchmark 必须展示版本名（v2.1）与三组指标，并在表格旁如实说明
 *    「V2 Top-1 / Failure Step 低于直接诊断、平均延迟更高」以及 Top-3 口径限制；
 * 4. 首页必须展示已保存的离线实验结果，并区分在线功能 / 离线结果 / Mock 样例。
 *
 * 数值来自仓库内已提交的实验产物（data/v2_experiments/*.json），因此这里可以断言
 * 结论性文案；若实验产物更新，应同步更新本 spec 的预期文案。
 */

function collectErrors(page: Page): string[] {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(`console.error: ${m.text()}`)
  })
  return errors
}

function serious(errors: string[]): string[] {
  return errors.filter(
    (e) => !e.includes('favicon') && !e.includes('net::ERR_') && !e.includes('status of 404'),
  )
}

test('V2 实验：Judge 标签来源 + 样本分母 + Benchmark 版本与如实对比', async ({ page }) => {
  const errors = collectErrors(page)
  await page.goto('/v2', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: 'V2 实验' })).toBeVisible({ timeout: 30_000 })

  // --- Judge 校准：标签来源与分母 ---
  const judge = page.locator('.card', { hasText: 'Judge 校准' }).first()
  await expect(judge).toBeVisible({ timeout: 30_000 })
  await expect(judge.getByText(/参考标签来源：合成参考标签/)).toBeVisible()
  await expect(judge.getByText(/使用合成参考标签，指标反映与该参考标签的一致程度/)).toBeVisible()
  await expect(judge.getByText(/agreement 分母为可评估样本数/)).toBeVisible()
  await expect(page.getByText(/基于人工标注样本/)).toHaveCount(0)

  // --- Benchmark：版本名 + 三组指标 + 如实对比与限制 ---
  const bench = page.locator('.card', { hasText: '公开 Benchmark · 三组根因归因对照' }).first()
  await expect(bench).toBeVisible()
  await expect(bench.getByText(/样本量 25 例/)).toBeVisible()
  await expect(bench.getByText('版本 v2.1', { exact: true })).toBeVisible()
  for (const method of ['baseline_b', 'baseline_a', 'tracepilot_v2']) {
    await expect(bench.getByText(method, { exact: false }).first()).toBeVisible()
  }
  await expect(bench.getByText(/与直接诊断的对比（如实说明，不做美化）/)).toBeVisible()
  // 结论：V2 的 Top-1 与 Failure Step 低于直接诊断，平均延迟更高
  await expect(bench.getByText(/V2 更低/).first()).toBeVisible()
  await expect(bench.getByText(/V2 更高/).first()).toBeVisible()
  // Top-3 候选数不同，不宜直接横比；v2.1 与评测样本相同、未设独立验证集
  await expect(bench.getByText(/Top-3 口径限制/)).toBeVisible()
  await expect(bench.getByText(/未另设独立验证集/).first()).toBeVisible()

  // --- 全页不应再出现「演示」字样 ---
  await expect(page.getByText(/演示/)).toHaveCount(0)

  expect(serious(errors), errors.join('\n')).toHaveLength(0)
})

test('首页：离线实验报告与功能状态（在线功能 / 离线结果 / Mock 样例分开标注）', async ({ page }) => {
  const errors = collectErrors(page)
  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible({ timeout: 30_000 })

  const card = page.locator('.card', { hasText: '离线实验报告与功能状态' }).first()
  await expect(card).toBeVisible({ timeout: 60_000 })
  await expect(card.getByText('已保存的离线实验结果')).toBeVisible()
  await expect(card.getByText(/公开 Benchmark 三组对照：已生成/)).toBeVisible()
  await expect(card.getByText(/Judge 校准：16 例参与评估 \/ 13 例可评估/)).toBeVisible()
  await expect(card.getByText(/合成参考标签/)).toBeVisible()
  await expect(card.getByText(/修复验证真实实验/)).toBeVisible()
  await expect(card.getByText(/Mock 样例轨迹/).first()).toBeVisible()
  await expect(card.getByText('在线可执行功能')).toBeVisible()

  // 入口可用：跳转 V2 实验页
  await card.getByRole('button', { name: 'V2 实验与报告' }).click()
  await expect(page.getByRole('heading', { name: 'V2 实验' })).toBeVisible({ timeout: 20_000 })

  expect(serious(errors), errors.join('\n')).toHaveLength(0)
})
