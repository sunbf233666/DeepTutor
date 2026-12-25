// node --test web/tests/math-tutor-handbook.test.mjs
// By default test a fresh copy. DEEPTUTOR_HANDBOOK may point to a packaged HTML file.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { JSDOM, VirtualConsole } from 'jsdom'

const root = fileURLToPath(new URL('../..', import.meta.url))
function build() {
  if (process.env.DEEPTUTOR_HANDBOOK) return readFileSync(process.env.DEEPTUTOR_HANDBOOK, 'utf8')
  const tmp = mkdtempSync(join(tmpdir(), 'math-handbook-'))
  const path = join(tmp, '高中数学复习手册.html')
  const venv = join(
    root,
    '.venv',
    process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python'
  )
  try {
    const python = existsSync(venv) ? venv : process.env.PYTHON || 'python'
    const args = ['-X', 'utf8', 'scripts/build_math_tutor_handbook.py', '--output', path]
    execFileSync(python, args, { cwd: root })
    execFileSync(python, [...args, '--check'], { cwd: root })
    return readFileSync(path, 'utf8')
  } finally {
    rmSync(tmp, { recursive: true, force: true })
  }
}
const html = build()
function open(t, url = pathToFileURL(join(root, '高中数学复习手册.html')).href, prior) {
  const errors = []
  const dom = new JSDOM(html, {
    url,
    runScripts: 'dangerously',
    virtualConsole: new VirtualConsole().on('jsdomError', error => errors.push(error.message)),
    beforeParse(w) {
      w.HTMLDialogElement.prototype.showModal = function () {
        this.open = true
      }
      w.HTMLDialogElement.prototype.close = function () {
        this.open = false
      }
      if (prior) w.localStorage.setItem('deeptutor-math-handbook-v1', prior)
    },
  })
  t.after(() => {
    dom.window.close()
    assert.deepEqual(errors, [])
  })
  const w = dom.window
  const get = selector => {
    const el = w.document.querySelector(selector)
    assert.ok(el, 'Missing ' + selector)
    return el
  }
  const click = selector => get(selector).click()
  function input(selector, value, type = 'input') {
    const el = get(selector)
    el.value = String(value)
    el.dispatchEvent(new w.Event(type, { bubbles: true }))
  }
  function submit(value) {
    input('#answer', value)
    click('form [type=submit]')
  }
  return { w, get, click, input, submit }
}

test('complete standalone file has no remote dependencies and every formula renders', t => {
  const { w, get } = open(t)
  const { document, katex } = w
  assert.match(get('meta[http-equiv]').content, /default-src 'none'/)
  assert.match(get('footer pre').textContent, /Khan Academy/)
  assert.equal(document.querySelectorAll('[src],link[href],iframe,object,form[action]').length, 0)
  assert.doesNotMatch(html, /@@[A-Z_]+@@/)
  const fonts = [...get('style').textContent.matchAll(/url\(([^)]+)\)/g)]
  assert.ok(fonts.length > 10)
  assert.ok(fonts.every(match => match[1].startsWith('data:font/woff2;base64,')))
  const chapters = JSON.parse(get('#course').textContent)
  const topics = chapters.flatMap(chapter => chapter.topics)
  const methods = topics.flatMap(topic => topic.methods)
  assert.equal(chapters.length, 19)
  assert.equal(new Set(topics.map(topic => topic.name)).size, 141)
  assert.equal(methods.length, 550)
  assert.ok(topics.every(topic => topic.methods.length >= 2))
  assert.equal(document.querySelectorAll('#list details').length, chapters.length)
  assert.equal(document.querySelectorAll('#list button').length, topics.length)
  assert.match(get('#storage').textContent, /仅本次/)
  assert.ok(document.querySelectorAll('#formulas .katex').length >= 1)
  assert.equal(document.querySelector('.fallback'), null)
  let count = 0
  for (const m of methods) {
    const fields = [
      m.cue,
      ...m.formulas,
      m.problem,
      ...m.steps,
      m.trap,
      m.check.prompt,
      m.check.why,
    ]
    assert.ok(
      fields.every(s => s.trim().length > 0),
      m.title
    )
    assert.ok(w.numberPair(m.check.answer), m.title)
    for (const field of fields) {
      assert.equal((field.match(/\$/g) || []).length % 2, 0, field)
      for (const match of field.matchAll(/\$([^$\n]+)\$/g)) {
        katex.renderToString(match[1], {
          strict: 'ignore',
          throwOnError: true,
          trust: false,
          maxSize: 10,
          maxExpand: 500,
        })
        count++
      }
    }
  }
  assert.ok(count > 1500)
})

test('book, chapter, topic, aliases and normalized formulas lead to navigable methods', t => {
  const { w, get, click, input } = open(t)
  input('#search', '必修第一册')
  assert.doesNotMatch(get('#list').textContent, /离心率/)
  for (const [query, label] of [
    ['选择性必修第二册', '数列'],
    ['圆锥曲线的方程', '圆锥曲线的方程'],
    ['离心率', '从方程读离心率'],
    ['等差乘等比', '错位相减'],
    ['ｘ × ２ ^ ｘ', '错位相减'],
    ['x²·2ˣ', '二次错位相减'],
    ['共焦点离心率', '共焦点'],
    ['x2^x', '错位相减'],
  ]) {
    input('#search', query)
    assert.ok(get('.result').textContent.includes(label), query)
  }
  get('#search').dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Enter' }))
  assert.match(get('h1').textContent, /错位相减/)
  assert.match(get('.basics p').textContent, /等差项乘等比项/)
  assert.equal(get('#steps').children.length, 6)
  assert.equal(get('#steps li:nth-child(2)').hidden, true)
  click('#next-step')
  assert.equal(get('#steps li:nth-child(2)').hidden, false)
  click('#all-steps')
  assert.equal(w.document.querySelectorAll('#steps li[hidden]').length, 0)
  click('#jump')
  assert.equal(w.document.querySelectorAll('#steps li[hidden]').length, 6)
  click('.method-nav button:nth-child(2)')
  assert.match(get('h1').textContent, /换公比/)
  assert.equal(get('#lab').hidden, false)
  click('.more button:first-child')
  assert.match(get('h1').textContent, /错位相减/)
  input('#search', '没有这个词')
  assert.match(get('.empty').textContent, /没有匹配/)
  click('#list button.bare')
  assert.equal(get('#search').value, '')
  assert.equal(w.document.querySelectorAll('#list details').length, 19)
})

test('illustrations reflect changed parameters and correct endpoint terms', t => {
  const { get, click, input } = open(t)
  click('[data-search="错位相减"]')
  click('#lab summary')
  assert.match(get('.lab-body [aria-live]').textContent, /98/)
  input('#lab label:nth-child(2) input', 3)
  assert.match(get('.lab-body [aria-live]').textContent, /426/)
  assert.equal(get('#plot tr:last-child td:last-child').textContent, '+4')
  click('[data-search="离心率"]')
  assert.match(get('h1').textContent, /从方程读离心率/)
  assert.equal(get('#plot ellipse').getAttribute('ry'), '78')
  input('#lab input', 4)
  assert.equal(get('#plot ellipse').getAttribute('ry'), '104')
  assert.match(get('.lab-body [aria-live]').textContent, /=0\.6/)
})

test('exact checks reject malformed and near-equal answers and accept equivalent values', t => {
  const { get, click, submit, input } = open(t)
  click('[data-search="错位相减"]')
  assert.match(get('#status').textContent, /不计分/)
  for (const invalid of ['1/0', '641+1', '1e2', '2 2']) {
    submit(invalid)
    assert.match(get('#feedback').textContent, /分母不能是/)
    assert.doesNotMatch(get('#status').textContent, /需复习/)
  }
  submit('642.00000000000000000001')
  assert.match(get('#feedback').textContent, /再试/)
  assert.equal(get('#solution').hidden, true)
  assert.match(get('#status').textContent, /需复习/)
  submit('１２８４／２')
  assert.match(get('#status').textContent, /已通过/)
  assert.equal(get('#solution').hidden, false)
  assert.match(get('#solution').textContent, /642/)
  click('[data-search="离心率"]')
  assert.equal(get('#answer').value, '')
  assert.equal(get('#solution').hidden, true)
  click('#reveal')
  assert.match(get('#status').textContent, /需复习/)
  assert.equal(get('#answer').disabled, true)
  click('#reveal')
  submit('2.60')
  assert.match(get('#status').textContent, /已通过/)
  input('#filter', 'passed', 'change')
  assert.match(get('#matches').textContent, /1 个方法/)
})

test('restores bookmarks and check states locally without keeping typed answers', t => {
  const origin = 'https://handbook.example.invalid/'
  const a = open(t, origin)
  a.click('[data-search="错位相减"]')
  a.click('#save')
  a.submit('1926/3')
  const state = a.w.localStorage.getItem('deeptutor-math-handbook-v1')
  assert.doesNotMatch(state, /1926/)
  const b = open(t, origin, state)
  b.click('[data-search="错位相减"]')
  assert.match(b.get('#status').textContent, /已通过/)
  assert.equal(b.get('#save').getAttribute('aria-pressed'), 'true')
  b.input('#search', '')
  b.input('#filter', 'saved', 'change')
  assert.match(b.get('.result').textContent, /错位相减/)
  b.click('#save')
  assert.match(b.get('.empty').textContent, /收藏/)
})

test('opens the exact chapter linked by the offline quiz and falls back on unknown names', t => {
  const url = 'file:///demo/高中数学复习手册.html#topic='
  const conic = open(t, url + encodeURIComponent('离心率'))
  assert.match(conic.get('h1').textContent, /从方程读离心率/)
  assert.equal(conic.w.document.querySelectorAll('.method-nav button').length, 7)
  const fallback = open(t, url + '%')
  assert.match(fallback.get('h1').textContent, /波峰/)
})

test('each knowledge point reaches a working experiment and all diagrams accept boundary values', t => {
  const { w, get, click, input } = open(t)
  assert.match(get('h1').textContent, /波峰/)
  assert.ok(get('#lab').open)
  assert.equal(w.eval('course.flatMap(c=>c.topics).filter(t=>!byName.has(t.name)).length'), 0)
  assert.equal(w.eval('byName.size'), 141)
  const links = [...w.document.querySelectorAll('#lab-index button')]
  assert.equal(links.length, 40)
  const labels = new Set()
  for (const link of links) {
    click('#experiments')
    assert.ok(get('#lab-list').open)
    link.click()
    assert.ok(!get('#lab-list').open && get('#lab').open)
    assert.ok(get('#topic').textContent.startsWith(link.querySelector('small').textContent))
    const summary = get('#lab summary').textContent
    labels.add(summary)
    const controls = Array.from(w.document.querySelectorAll('#lab label input'))
    assert.ok(controls.length >= 1 && controls.length <= 2, summary)
    for (const [i, control] of controls.entries()) {
      const plots = new Set()
      for (const value of [control.min, control.max]) {
        input('#lab label:nth-child(' + (i + 1) + ') input', value)
        const plot = get('#plot')
        const caption = get('#lab [aria-live]').textContent
        assert.ok(plot.children.length && caption.length, summary)
        assert.doesNotMatch(plot.innerHTML + caption, /NaN|undefined|Infinity|<script/i, summary)
        assert.equal(w.document.querySelector('#lab .fallback'), null, summary)
        plots.add(plot.innerHTML + caption)
      }
      assert.equal(plots.size, 2, summary)
    }
  }
  assert.equal(labels.size, links.length)
  click('#experiments')
  click('#close-labs')
  assert.ok(!get('#lab-list').open)
})

test('zero, strict boundaries, derivatives, grouping and conditional probability are handled explicitly', t => {
  const { get, w, input, click } = open(t)
  const experiment = name => {
    input('#search', name)
    click('.result')
    assert.ok(!get('#lab').hidden)
  }
  const readout = () => get('#lab-output').textContent
  const change = (val, i = 1) => input('#lab label:nth-child(' + i + ') input', val)
  experiment('一元二次不等式')
  change(0)
  assert.match(readout(), /1 个不同零点.*无解/)
  change(-1, 2)
  assert.match(readout(), /x ≠ 0/)
  experiment('直线斜率')
  change(0)
  assert.match(readout(), /斜率不存在/)
  experiment('切线方程')
  assert.match(readout(), /同号，无极值/)
  change(2, 2)
  assert.match(readout(), /负变正，有极小值/)
  experiment('方差与标准差')
  assert.match(readout(), /平均数 4中位数 4方差 2极差 4/)
  change(16)
  assert.match(readout(), /平均数 6中位数 4方差 26极差 14/)
  experiment('分段函数')
  change(0.9)
  assert.match(readout(), /2\.9/)
  change(1)
  assert.match(readout(), /f\(1\) = 2/)
  experiment('条件概率')
  assert.match(readout(), /P\(B \| A\) = 9\/18/)
  change(1)
  assert.match(readout(), /10\/36两事件独立/)
  experiment('向量数量积')
  change(90)
  assert.match(readout(), /数量积为零/)
  experiment('二项分布')
  change(100)
  assert.match(readout(), /E\(X\) = 5D\(X\) = 0/)
  experiment('圆与圆的位置关系')
  change(2)
  assert.match(readout(), /内切/)
  change(6)
  assert.match(readout(), /外切/)
  change(4, 2)
  change(0)
  assert.match(readout(), /重合/)
  assert.equal(w.document.querySelector('.fallback'), null)
})

test('practice links follow the selected method or fall back to the named topic', t => {
  const { get, input, click } = open(t, 'file:///demo/高中数学复习手册.html#topic=条件概率')
  assert.ok(!get('#practice').hidden)
  assert.equal(
    decodeURIComponent(get('#practice').href),
    'file:///demo/打开体验.html#practice=条件概率&drill=-59'
  )
  input('#search', '三视图')
  click('.result')
  const labels = [...get('.method-nav').querySelectorAll('button')].map(b => b.textContent)
  assert.equal(new Set(labels).size, labels.length)
  assert.ok(!labels.includes('选读'))
  assert.match(decodeURIComponent(get('#practice').href), /#practice=三视图/)
  const alone = open(t, 'file:///demo/book.html')
  assert.ok(alone.get('#practice').hidden)
})
