import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';

const browser = await chromium.launch({channel:'chrome'});
async function login(name, width) {
  const page = await browser.newPage({viewport:{width,height:840}});
  page.setDefaultTimeout(12000);
  page.on('pageerror', error => console.error(error.message));
  page.on('response', response => {
    if (response.status() >= 400) console.error(response.status(), new URL(response.url()).pathname);
  });
  await page.goto('http://localhost:5173/radar');
  await page.fill('#username',name);
  await page.fill('#password',process.env.RADAR_TEST_PASSWORD);
  await page.click('.auth-submit');
  await page.getByRole('heading',{name:'Opportunity Radar'}).waitFor();
  return page;
}
try {
  const admin = await login('radar_ipc',1280);
  await admin.getByRole('button',{name:'Sync now'}).waitFor();
  const deadline = new Date(Date.now()+5*86400000).toISOString().slice(0,16);
  await admin.getByText('Suggested from the source').waitFor();
  for (const [field, expected] of Object.entries({company:'Example',title:'Test Intern',location:'Remote',
    url:'https://careers.example.org/apply',deadline:'',cgpa:''})) {
    assert.equal(await admin.inputValue('input[name="'+field+'"]'), expected);
  }
  const verify = admin.locator('form input[type=checkbox]');
  assert.equal(await verify.isChecked(),false);
  await verify.check();
  const mode = admin.locator('select[name=deadline_type]');
  for (const option of ['ROLLING','UNDISCLOSED']) {
    await mode.selectOption(option);
    assert.equal(await admin.locator('input[name=deadline]').count(),0);
    assert.equal(await verify.isChecked(),false);
  }
  await mode.selectOption('FIXED');
  assert.equal(await admin.locator('input[name=deadline]').isVisible(),true);
  await verify.check();
  await admin.fill('input[name=title]', 'Reviewed intern');
  assert.equal(await verify.isChecked(),false);
  // Simulate a completed manual sync without requesting live RSS on this CI runner.
  await admin.route('**/api/v1/radar/', route => route.request().method() === 'POST'
    ? route.fulfill({json:{imported:0},headers:{'Access-Control-Allow-Origin':'http://localhost:5173'}})
    : route.continue());
  const refreshed = admin.waitForResponse(r=>r.url().endsWith('/api/v1/radar/') && r.request().method()==='GET');
  await admin.getByRole('button',{name:'Sync now'}).click();
  await refreshed;
  assert.equal(await admin.inputValue('input[name=title]'),'Reviewed intern');
  console.log('Draft fields populated, missing facts blank, verification reset on edit');
  for (const [key,value] of Object.entries({deadline,skills:'Python',cgpa:'7'})) {
    await admin.fill('input[name="'+(key==='skills'?'required_skills':key)+'"]',value);
  }
  await admin.check('form input[type=checkbox]');
  await admin.getByText('Approve and notify').click();
  await admin.getByText('Withdraw').waitFor();
  console.log('IPC approved one 2027 draft');
  const student = await login('radar_student',390);
  assert.equal(await student.getByText(/Automatic imports are paused/).count(),0);
  assert.equal(await student.getByRole('checkbox',{name:'Daily email digest'}).isChecked(), false);
  const link = student.getByRole('link',{name:/Register at/});
  await link.waitFor();
  assert.equal(await link.getAttribute('href'),'https://careers.example.org/apply');
  assert.ok(await student.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await student.getByRole('button',{name:'Save',exact:true}).click();
  await student.getByText('Unsave',{exact:true}).waitFor();
  await student.getByText('Mark as applied').click();
  await student.getByText('Mark as applied').waitFor({state:'detached'});
  await student.goto('http://localhost:5173/notifications');
  await student.getByText('Open Opportunity Radar').click();
  await student.getByText('Unsave',{exact:true}).waitFor();
  console.log('Mobile student match, external destination, save, applied state and alert verified');

  const late = await login('radar_late', 390);
  await late.goto('http://localhost:5173/notifications');
  await late.getByText('No notifications yet').waitFor();
  async function setSkills(skills) {
    await late.goto('http://localhost:5173/profile');
    await late.getByText(/Your university has verified/).waitFor();
    await late.getByRole('textbox', {name:/^Skills \(comma-separated\)/}).fill(skills);
    await late.getByRole('button',{name:'Save profile'}).click();
    await late.getByText('Your student profile has been saved.').waitFor();
  }
  await setSkills('SQL, Python');
  await late.goto('http://localhost:5173/notifications');
  await late.getByText('New off-campus match').waitFor();
  await late.getByRole('button',{name:'Mark as read'}).click();
  await late.getByText(/all caught up/).waitFor();
  await setSkills('SQL');
  await setSkills('SQL, Python');
  await late.goto('http://localhost:5173/notifications');
  await late.getByText(/all caught up/).waitFor();
  assert.equal(await late.getByText('New off-campus match').count(), 1);
  await late.getByRole('link',{name:'Open Opportunity Radar'}).click();
  await late.getByRole('link',{name:/Register at/}).waitFor();
  console.log('Late eligibility, read state, duplicate prevention and alert navigation verified');
} finally {
  await browser.close();
}
