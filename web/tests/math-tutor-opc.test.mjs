// Run with node --test web/tests/math-tutor-opc.test.mjs after installing web dependencies.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { JSDOM, VirtualConsole } from 'jsdom'

const source = readFileSync(
  new URL('../../examples/math-tutor-opc/index.html', import.meta.url),
  'utf8'
)

function lesson(t, url = 'https://offline.example.invalid/') {
  const errors = []
  const dom = new JSDOM(source, {
    url,
    runScripts: 'dangerously',
    virtualConsole: new VirtualConsole().on('jsdomError', error => errors.push(error.message)),
    beforeParse(w) {
      w.scrollTo = () => {}
    },
  })
  const { document, Event } = dom.window
  t.after(() => {
    dom.window.close()
    assert.deepEqual(errors, [])
  })
  const get = selector => {
    const el = document.querySelector(selector)
    assert.ok(el, 'Missing ' + selector)
    return el
  }
  const click = selector => get(selector).click()
  function input(selector, value) {
    const el = get(selector)
    el.value = String(value)
    el.dispatchEvent(new Event('input', { bubbles: true }))
    el.dispatchEvent(new Event('change', { bubbles: true }))
  }
  function submit(answer) {
    if (answer != null) input('#answer', answer)
    click('#answer-form [type=submit]')
  }
  return { get, click, input, submit, document }
}

test('from a missed interval to a transfer question, correction and Obsidian note', t => {
  const { get, click, input, submit } = lesson(t)
  click('#goal-form [type=submit]')
  click('.btn-row [data-action=practice]')
  click('[data-action=sample-wrong]')
  submit()
  assert.match(get('.why').textContent, /多加了一次公差/)
  assert.match(get('.scoreline').textContent, /33%/)
  click('.recommend [data-action=practice]')
  assert.match(get('#answer-form').textContent, /第 7 班在 6:44/)
  submit('58')
  assert.match(get('.scoreline').textContent, /50%/)
  assert.match(get('.recommend').textContent, /回原题订正/)
  click('.recommend [data-action=practice]')
  click('input[value=B]')
  submit()
  assert.match(get('.scoreline').textContent, /60%/)
  click('.recommend [data-action=notes]')
  input('#note', '起点在第 m 项，就加 n − m 次公差。')
  click('[data-action=save-note]')
  click('[data-action=download]')
  const md = get('#modal textarea').value
  assert.match(md, /加 n − m 次公差/)
  assert.match(md, /第 9 班 \| 6:58 \| 7:12/)
  assert.match(md, /第 10 班 \| 7:05 \| 7:19/)
  assert.match(md, /商汤小浣熊/)
})

test('bus question handles every trip, invalid answers, evidence and retry without storage', t => {
  const { get, click, input, submit, document } = lesson(t, 'file:///offline/index.html')
  click('[data-action=bus]')
  assert.equal(document.querySelector('#bus-n'), null)
  submit('6:58')
  assert.match(get('#answer-alert').textContent, /未计分/)
  click('[data-action=sample-wrong]')
  submit()
  assert.match(get('.why .evidence').textContent, /9 − 1/)
  assert.match(get('.why h2').textContent, /^起点错位/)
  const clock = n => Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0')
  for (let trip = 1; trip <= 10; trip++) {
    input('#bus-n', trip)
    const at = 6 * 60 + 2 + (trip - 1) * 7
    assert.ok(get('.trace b').textContent.endsWith(clock(at)))
    assert.ok(get('.trace.off b').textContent.endsWith(clock(at + 14)))
    assert.equal(get('#bus-which').textContent, '第 ' + trip + ' 班')
  }
  click('.recommend [data-action=practice]')
  submit('72')
  assert.match(get('.why h2').textContent, /可能的错因/)
  click('.recommend [data-action=practice]')
  submit('答案：58 分钟')
  assert.match(get('.why h2').textContent, /已订正/)
})

test('all nine exercises can be started and answered from the sample paper', t => {
  const { get, click, submit, document } = lesson(t)
  assert.match(get('.footnote').textContent, /9 道练习/)
  click('[data-action=api]')
  assert.match(get('#modal').textContent, /刷新列表/)
  assert.equal(document.querySelector('#modal input'), null)
  click('[data-action=close]')
  click('#goal-form [type=submit]')
  const solutions = {
    seq: ['20', '−7', '58'],
    ellipse: ['A', '12'],
    derivative: ['96', '54'],
    mono: ['B', '3'],
  }
  for (const [key, values] of Object.entries(solutions)) {
    for (const [i, value] of values.entries()) {
      click('[data-action=paper]')
      assert.equal(document.querySelectorAll('.paper-line').length, 9)
      click('.paper-line[data-key=' + key + '][data-index="' + i + '"]')
      submit(value)
      assert.equal(get('.why .pill').textContent, '答对')
    }
  }
})
