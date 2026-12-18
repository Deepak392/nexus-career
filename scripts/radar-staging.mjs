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
  for (const [key,value] of Object.entries({company:'Example',location:'Remote',deadline,
    skills:'Python',url:'https://careers.example.org/apply',cgpa:'7'})) {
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
} finally {
  await browser.close();
}
