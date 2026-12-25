// Run with node --test web/tests/math-tutor-opc.test.mjs after installing web dependencies.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { JSDOM, VirtualConsole } from 'jsdom'

const source = readFileSync(
  process.env.DEEPTUTOR_DEMO ||
    new URL('../../examples/math-tutor-opc/index.html', import.meta.url),
  'utf8'
)

const extended = source.includes('id="offline-course"')
const questionCount = extended ? 205 : 13
const storageKey = 'deeptutor-math-opc-v1'
function lesson(t, url = 'https://offline.example.invalid/', prior) {
  const errors = []
  const dom = new JSDOM(source, {
    url,
    runScripts: 'dangerously',
    virtualConsole: new VirtualConsole().on('jsdomError', error => errors.push(error.message)),
    beforeParse(w) {
      w.scrollTo = () => {}
      if (prior) w.localStorage.setItem(storageKey, JSON.stringify(prior))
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
  function check(...answers) {
    answers.forEach((answer, i) => input('#check-' + i, answer))
    click('#check-form [type=submit]')
  }
  function openQuestion(key, i) {
    click('[data-action=paper]')
    assert.equal(document.querySelectorAll('.paper-line').length, questionCount)
    click(`.paper-line[data-key="${key}"][data-index="${i}"]`)
  }
  function snapshot() {
    return JSON.parse(dom.window.localStorage.getItem(storageKey))
  }
  return { get, click, input, submit, check, openQuestion, snapshot, document, w: dom.window }
}

test('repair one step, solve a new problem, correct the original and export the evidence', t => {
  const { get, click, input, submit, check, document, snapshot } = lesson(t)
  click('[data-action=demo]')
  assert.match(get('#answer').value, /答案：23/)
  submit()
  assert.match(get('.why').textContent, /多加了一次公差/)
  assert.match(get('.scoreline').textContent, /33%/)
  assert.equal(document.querySelector('.practice-steps'), null)
  check('5/0')
  assert.match(get('#check-alert').textContent, /未计分/)
  assert.equal(snapshot().attempts[0].path.repairs.length, 0)
  check(6)
  assert.match(get('.nudge').textContent, /箭头/)
  check(4)
  assert.match(get('.nudge').textContent, /6 − 1 = □/)
  assert.equal(document.querySelector('.check-question'), null)
  assert.equal(get('.score strong').textContent, '33%')
  check(5)
  assert.match(get('.check-question').textContent, /剧场座位/)
  assert.doesNotMatch(get('.diagnosis').textContent, /39|参考步骤/)
  assert.equal(get('.score strong').textContent, '33%')
  check(7, '')
  assert.match(get('#check-alert').textContent, /未计分/)
  assert.equal(snapshot().attempts[0].path.trials.length, 0)
  check(7, 39)
  assert.match(get('.scoreline').textContent, /50%/)
  assert.match(get('.recommend').textContent, /暂不补讲/)
  assert.equal(document.querySelector('.reteach'), null)
  click('.recommend [data-action=practice]')
  assert.equal(get('#answer').value, '')
  click('input[value=B]')
  submit()
  assert.match(get('.scoreline').textContent, /60%/)
  assert.match(get('.recommend').textContent, /换题和原题都通过/)
  click('.recommend [data-action=notes]')
  input('#note', '起点在第 m 项，就加 n − m 次公差。')
  click('[data-action=save-note]')
  click('[data-action=download]')
  const md = get('#modal textarea').value
  assert.match(md, /加 n − m 次公差/)
  assert.match(md, /第 1 次独立换题.*剧场座位/)
  assert.match(md, /换题通过.*33% → 50%/)
  assert.match(md, /掌握度 50% → 60%/)
  assert.match(md, /6（待改） → 4（待改） → 5（对）/)
  assert.match(md, /等差求和/)
  click('[data-action=close]')
  click('.tab[data-action=review]')
  assert.match(get('.records').textContent, /已订正/)
  assert.match(get('.records').textContent, /独立换题/)
  click('.record [data-action=practice]')
  submit(20)
  assert.match(get('.scoreline').textContent, /本次未计分/)
  assert.equal(get('.score strong').textContent, '60%')
})

test('a correct final number cannot skip a missed step and retests use fresh data', t => {
  const { get, click, submit, check, snapshot, document } = lesson(t)
  click('[data-action=demo]')
  submit()
  check(5)
  check(6, 39)
  assert.match(get('#method-heading').textContent, /结果正确，但关键步骤/)
  assert.match(get('.reteach').textContent, /11 − 4 = 7/)
  assert.equal(get('.score strong').textContent, '33%')
  assert.equal(document.querySelector('#check-form'), null)
  click('[data-action=retest]')
  assert.match(get('.check-question').textContent, /第 13 排/)
  assert.equal(get('#check-1').value, '')
  check(8, 39)
  assert.match(get('#method-heading').textContent, /关键步骤已掌握/)
  assert.match(get('.reteach').textContent, /20 \+ 8 × 4 = 52/)
  click('[data-action=retest]')
  check(9, 67)
  assert.match(get('.recommend').textContent, /补讲后已独立通过/)
  assert.equal(get('.score strong').textContent, '50%')
  assert.deepEqual(
    snapshot().attempts[0].path.trials.map(r => r.round),
    [0, 1, 2]
  )
  click('.tab[data-action=notes]')
  click('[data-action=download]')
  assert.match(get('#modal textarea').value, /第 3 次独立换题/)
  assert.match(get('#modal textarea').value, /补讲.*20 \+ 8 × 4 = 52/)
})

test('bus question handles every trip, invalid answers, evidence and retry without storage', t => {
  const { get, click, input, submit, check, document } = lesson(t, 'file:///offline/index.html')
  click('[data-action=bus]')
  assert.equal(document.querySelector('#bus-n'), null)
  submit('6:58')
  assert.match(get('#answer-alert').textContent, /未计分/)
  click('[data-action=sample-wrong]')
  submit()
  assert.match(get('.why .evidence').textContent, /9 − 1/)
  assert.match(get('.why h2').textContent, /^起点错位/)
  assert.equal(document.querySelector('#bus-n'), null)
  check(6)
  assert.match(get('.check-question').textContent, /步道标牌/)
  check(5, 33)
  assert.equal(document.querySelector('#bus-n'), null)
  click('.recommend [data-action=practice]')
  submit('72')
  assert.match(get('.why h2').textContent, /可能的错因/)
  check(6)
  check(6, 44)
  assert.match(get('.scoreline').textContent, /本次未计分/)
  click('.recommend [data-action=practice]')
  submit('答案：58 分钟')
  assert.match(get('.why h2').textContent, /已订正/)
  const clock = n => Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0')
  for (let trip = 1; trip <= 10; trip++) {
    input('#bus-n', trip)
    const at = 6 * 60 + 2 + (trip - 1) * 7
    assert.ok(get('.trace b').textContent.endsWith(clock(at)))
    assert.ok(get('.trace.off b').textContent.endsWith(clock(at + 14)))
    assert.equal(get('#bus-which').textContent, '第 ' + trip + ' 班')
  }
  click('.tab[data-action=notes]')
  click('[data-action=download]')
  const md = get('#modal textarea').value
  assert.match(md, /第 9 班 \| 6:58 \| 7:12/)
  assert.match(md, /第 10 班 \| 7:05 \| 7:19/)
  assert.match(md, /商汤小浣熊/)
})

test('every built-in mistake has an independently graded repair and transfer task', t => {
  const { get, click, check, submit, openQuestion, document } = lesson(t)
  click('#goal-form [type=submit]')
  const cases = [
    ['seq', 0, 5, 7, 39],
    ['seq', 1, 2, 1, 12],
    ['seq', 2, 6, 5, 33],
    ['ellipse', 0, 'y 轴', 'X', 12],
    ['ellipse', 1, 144, 64, 16],
    ['ecc', 0, 4, 5, '10 / 26'],
    ['ecc', 1, 5, 17, '17/15'],
    ['sum', 0, '−2', '−3', 426],
    ['sum', 1, 2, 3, 228],
    ['derivative', 0, 3, 4, 108],
    ['derivative', 1, 2, -2, -216],
    ['mono', 0, '小于', '＜', 7],
    ['mono', 1, '左', '左端点', 7],
  ]
  for (const [key, i, repair, step, result] of cases) {
    const id = key + '-' + i
    openQuestion(key, i)
    click('[data-action=sample-wrong]')
    submit()
    assert.doesNotMatch(get('.why h2').textContent, /可能的错因|答案有偏差/, id)
    assert.equal(document.querySelectorAll('#check-form input').length, 1, id)
    assert.equal(document.querySelector('.practice-steps'), null, id)
    check(repair)
    assert.equal(document.querySelectorAll('#check-form input').length, 2, id)
    assert.equal(document.querySelector('.step-tip'), null)
    check(step, result)
    assert.match(get('#method-heading').textContent, /都正确/, id)
    assert.equal(get('.recommend [data-action=practice]').dataset.index, String(i))
  }
})

test('a pending check survives tabs, the sample paper and reload without leaking worked answers', t => {
  const page = lesson(t)
  page.click('[data-action=bus]')
  page.submit('72')
  page.click('.tab[data-action=review]')
  assert.equal(page.document.querySelector('.practice-steps'), null)
  assert.equal(page.document.querySelector('[data-action=replay-bus]'), null)
  page.click('.record [data-action=practice]')
  page.openQuestion('seq', 2)
  assert.equal(page.document.querySelector('#answer-form'), null)
  page.click('.tab[data-action=notes]')
  page.click('[data-action=use-note]')
  page.click('[data-action=download]')
  assert.doesNotMatch(page.get('#modal textarea').value, /6:58|6 次发车间隔|58 分钟|双时间轴/)
  page.click('[data-action=close]')
  page.click('.tab[data-action=practice]')
  page.check(6)
  page.input('#check-0', 5)
  const restored = lesson(t, undefined, page.snapshot())
  restored.click('[data-action=resume]')
  assert.equal(restored.get('#check-0').value, '5')
  assert.equal(restored.get('#check-1').value, '')
  restored.check(5, 32)
  const reteach = lesson(t, undefined, restored.snapshot())
  reteach.click('[data-action=resume]')
  assert.match(reteach.get('.reteach').textContent, /33 米/)
  reteach.click('[data-action=retest]')
  reteach.check(6, 44)
  assert.equal(reteach.get('.score strong').textContent, '50%')
  assert.equal(reteach.snapshot().attempts.length, 1)
})

test('a correct result next to a known false step triggers a neutral check', t => {
  const page = lesson(t)
  page.click('[data-action=demo]')
  page.submit(page.get('#answer').value.replace('答案：23', '答案：20'))
  assert.match(page.get('#method-heading').textContent, /过程还要核对/)
  assert.equal(page.get('.score strong').textContent, '待测')
  assert.equal(page.document.querySelector('.practice-steps'), null)
  const restored = lesson(t, undefined, page.snapshot())
  restored.click('[data-action=resume]')
  assert.match(restored.get('#method-heading').textContent, /过程还要核对/)
  restored.check(5)
  restored.check(7, 39)
  assert.match(restored.get('.recommend').textContent, /回原题订正/)
})

test('legacy pending work migrates without losing its score or exposing the old solution', t => {
  const original = lesson(t)
  original.click('[data-action=demo]')
  original.submit()
  const previous = original.snapshot()
  delete previous.ratings
  delete previous.attempts[0].path
  previous.attempts[0].detail = 'Old explanation revealed the answer'
  const restored = lesson(t, undefined, previous)
  restored.click('[data-action=resume]')
  assert.doesNotMatch(restored.get('.diagnosis').textContent, /Old explanation/)
  assert.equal(restored.get('.score strong').textContent, '33%')
  restored.check(5)
  restored.check(7, 39)
  assert.equal(restored.get('.score strong').textContent, '50%')
})

test('new lessons explain the formulas, update their diagrams and export the derivations', t => {
  const { click, get, input } = lesson(t)
  input('#goal', '高二，想弄懂圆锥曲线离心率')
  click('#goal-form [type=submit]')
  assert.match(get('.formula').textContent, /e = c\/a/)
  assert.match(get('.guide-panels').textContent, /c² = a² \+ b²/)
  assert.match(get('.guide-panels').textContent, /抛物线的 e 等于 1/)
  assert.match(get('#readout').textContent, /椭圆 e ≈ 0.6/)
  input('#range-0', 3)
  assert.match(get('#readout').textContent, /椭圆 e ≈ 0.8/)
  assert.match(get('#readout').textContent, /双曲线 e ≈ 1.166/)
  click('[data-action=home]')
  input('#goal', '请教我 x2^x')
  click('#goal-form [type=submit]')
  assert.match(get('.formula').textContent, /n − 1/)
  assert.match(get('.guide-panels').textContent, /q = 1/)
  assert.match(get('.guide-panels').textContent, /裂项/)
  let total = 0
  for (let n = 1; n <= 7; n++) {
    input('#range-0', n)
    total += n * 2 ** n
    assert.equal(get('#readout span:last-child').textContent.split(' = ').at(-1), String(total))
  }
  click('.tab[data-action=notes]')
  click('[data-action=download]')
  assert.match(get('#modal textarea').value, /计算 2Sₙ − Sₙ/)
})

test('all thirteen exercises can be started and answered from the sample paper', t => {
  const { get, click, submit, openQuestion, document } = lesson(t)
  assert.match(get('.footnote').textContent, new RegExp(questionCount + ' 道练习'))
  click('[data-action=api]')
  assert.match(get('#modal').textContent, /刷新列表/)
  assert.equal(document.querySelector('#modal input'), null)
  click('[data-action=close]')
  click('#goal-form [type=submit]')
  const solutions = {
    seq: ['20', '−7', '58'],
    ellipse: ['A', '12'],
    ecc: ['e = 0.800', '10 / 6'],
    sum: ['S₄ = 98', 'T = 102'],
    derivative: ['96', '54'],
    mono: ['B', '3'],
  }
  for (const [key, values] of Object.entries(solutions)) {
    for (const [i, value] of values.entries()) {
      openQuestion(key, i)
      submit(value)
      assert.equal(get('.why .pill').textContent, '答对')
    }
  }
})

test('only the published name links to the companion handbook in the same directory', t => {
  const standalone = lesson(t, 'file:///source/index.html')
  assert.equal(standalone.document.querySelector('.handbook-link'), null)
  const packet = lesson(t, 'file:///demo/打开体验.html')
  const home = packet.get('.handbook-link')
  assert.equal(decodeURIComponent(home.href), 'file:///demo/高中数学复习手册.html')
  assert.match(home.textContent, /550 组例题/)
  packet.click('#goal-form [type=submit]')
  const chapter = packet.get('.guide-panels a')
  assert.equal(
    decodeURIComponent(chapter.href),
    'file:///demo/高中数学复习手册.html#topic=' + (extended ? '条件概率' : '等差数列')
  )
})

// Check both the editable demonstration and, when present, the release-only
// course data. See scripts/build_math_tutor_handbook.py --demo-output.
test(
  'offline lesson, original drill, and two-step checkpoints cover the whole curriculum',
  { skip: !extended },
  t => {
    const { get, w } = lesson(t)
    const packet = JSON.parse(get('#offline-course').textContent)
    assert.equal(packet.topics.length, 141)
    assert.equal(packet.methods, 550)
    assert.equal(new Set(packet.topics.map(t => t.chapter)).size, 19)
    assert.equal(w.eval('topicKeys.length'), 141)
    assert.match(get('#math-license').content.textContent, /Khan Academy/)
    assert.equal(
      w.document.querySelectorAll('link[href],script[src],iframe,form[action]').length,
      0
    )
    assert.equal(w.eval('questionCount'), questionCount)
    const validation = w.eval(`
    (()=>{
      const failures=[],ids=new Set(),samples=new Set();
      for(const [key,t] of Object.entries(topics)){
        if(!t.questions.length||!guides[key]?.length||!t.controls?.length)failures.push(t.title);
        if(matchTopic(t.title)!==key)failures.push('name '+t.title);
        if(t.plot){
          const [svg,metrics]=t.plot(...t.controls.map(v=>v[4]));
          if(!svg||!metrics.length||/undefined|NaN|Infinity/.test(svg+metrics))failures.push(t.title+' 图');
        }
        for(const [i,q] of t.questions.entries()){
          state.key=key; index=i;
          const id=qid(),method=methods[id];
          if(!q.ref)continue;
          if(!method||ids.has(q.ref)||!q.sample||q.sample.includes('答案：'))failures.push(id);
          ids.add(q.ref);
          if(samples.has(q.sample))failures.push('same step '+id);
          samples.add(q.sample);
          const answer=extract(q,q.worked);
          if(!answer||!explain(q,q.worked,answer).correct)failures.push('answer '+id);
          if(explain(q,q.sample,null).evidence!==q.sample)failures.push('sample '+id);
          if(!explain(q,q.sample+'\\n'+q.worked,answer).conflict)failures.push('conflict '+id);
          if(!explain(q,'不是'+q.sample+'\\n'+q.worked,answer).correct)failures.push('negation '+id);
          if(explain(q,'答案：'+(q.options?(q.key==='A'?'B':'A'):'-1234'),{value:'-1234'}).evidence)failures.push('inference '+id);
          if(!fieldValue(String(method.field[1]),method.field[1]))failures.push('repair '+id);
          const prompts=new Set([q.text,method.field[0]]);
          for(let round=0;round<method.slots;round++){
            const slot=method.next(round);
            if(prompts.has(slot.text)||slot.fields.length!==2||!slot.steps.length)failures.push('variant '+id);
            prompts.add(slot.text);
            for(const [label,number] of slot.fields){
              if(!label||!fieldValue(String(number),number)||fieldValue('7777781',number)!==false||fieldValue('1/0',number)!==null)failures.push('fields '+id);
            }
          }
        }
      }
      return {failures,count:ids.size};
    })()
  `)
    assert.deepEqual([...validation.failures], [])
    assert.equal(validation.count, questionCount - 13)
  }
)

test(
  'a probability error line alone triggers two independent attempts before returning to the original',
  { skip: !extended },
  t => {
    const { get, click, input, submit, check, snapshot, document } = lesson(t)
    click('[data-action=spotlight][data-key="p59"]')
    assert.equal(get('#answer').value, '条件概率=3/36')
    submit()
    assert.match(get('.evidence').textContent, /3\/36/)
    assert.equal(document.querySelector('.practice-steps'), null)
    check(5)
    assert.match(get('.check-question').textContent, /红蓝/)
    assert.equal(get('#check-0').value, '')
    check(5, '1/2')
    assert.match(get('#method-heading').textContent, /结果正确，但关键步骤/)
    assert.match(get('.reteach').textContent, /应填 4/)
    click('[data-action=retest]')
    check(5, '2/5')
    assert.match(get('#method-heading').textContent, /都正确/)
    click('.recommend [data-action=practice]')
    submit('0.6')
    assert.match(get('.scoreline').textContent, /60%/)
    assert.equal(snapshot().attempts.length, 2)
    click('.tab[data-action=notes]')
    click('[data-action=download]')
    const md = get('#modal textarea').value
    assert.match(md, /条件概率先数/)
    assert.match(md, /第 2 次独立换题/)
    assert.match(md, /2\/5/)
    click('[data-action=close]')
    input('.map [data-lookup]', '极化恒等式')
    const row = get('.map [data-key="p243"]')
    assert.equal(row.hidden, false)
    assert.equal(row.closest('details').open, true)
    assert.equal(get('.map [data-key="p59"]').hidden, true)
    row.click()
    assert.match(get('.topic-head h1').textContent, /向量数量积/)
    assert.ok(get('.guide-panels .katex'))
    click('[data-action=paper]')
    input('#modal [data-lookup]', '锥体里的沙子')
    assert.equal(document.querySelectorAll('.paper-line:not([hidden])').length, 1)
    click('#modal .paper-line:not([hidden])')
    assert.match(get('.problem').textContent, /细沙/)
  }
)

test(
  'the handbook can open the relevant drill and failed transfers do not generate false credit',
  { skip: !extended },
  t => {
    const { get, click, submit, check, snapshot, document } = lesson(
      t,
      'https://offline.example.invalid/打开体验.html#practice=向量数量积&drill=-243'
    )
    assert.match(get('.problem').textContent, /求数量积/)
    click('[data-action=sample-wrong]')
    submit()
    check(-15)
    check(-8, 0)
    assert.match(get('#method-heading').textContent, /关键步骤已掌握/)
    click('[data-action=retest]')
    check(0, 12)
    assert.match(get('.diagnosis').textContent, /回原题重做/)
    assert.equal(document.querySelector('[data-action=retest]'), null)
    assert.equal(get('.score strong').textContent, '33%')
    click('.nudge [data-action=practice]')
    submit('14')
    assert.match(get('#method-heading').textContent, /先独立检查/)
    assert.equal(document.querySelector('.evidence'), null)
    check(-15)
    assert.match(get('#method-heading').textContent, /复习不加分/)
    check(-8, -29)
    assert.equal(snapshot().ratings.p243.value, 33)
    assert.equal(snapshot().attempts.at(-1).path.grade.counted, false)
  }
)

test(
  'challenge filter combines with search, then reports the exact variance step',
  { skip: !extended },
  t => {
    const { click, input, get, document, submit, check } = lesson(t)
    click('[data-action=challenges]')
    const count = () => document.querySelectorAll('.paper-line:not([hidden])').length
    assert.equal(count(), 36)
    assert.ok(get('[data-challenges]').checked)
    click('[data-challenges]')
    assert.equal(count(), questionCount)
    input('#modal [data-lookup]', '方差与标准差')
    assert.ok(count() > 1)
    click('[data-challenges]')
    assert.equal(count(), 1)
    click('.paper-line:not([hidden])')
    assert.match(get('.problem').textContent, /甲组有 4 个数据/)
    click('[data-action=sample-wrong]')
    submit()
    assert.match(get('.evidence').textContent, /合并方差/)
    check(60)
    check('72', '34/3')
    assert.match(get('#method-heading').textContent, /都正确/)
    click('.recommend [data-action=practice]')
    submit('10')
    assert.match(get('.practice-steps').textContent, /两组均值偏离总均值.*＝60/)
  }
)

test(
  'inequality text in the challenge solution cannot turn into HTML tags',
  { skip: !extended },
  t => {
    const { click, input, get, submit } = lesson(t)
    click('[data-action=challenges]')
    input('#modal [data-lookup]', '换元后基本不等式')
    click('.paper-line:not([hidden])')
    submit('2')
    assert.match(get('.practice-steps').textContent, /1≤u<v≤4/)
  }
)
