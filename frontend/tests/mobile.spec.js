const {test,expect}=require('@playwright/test');
for (const width of [375,390,1366]) {
 test('responsive resume form and theme '+width,async({page})=>{
  await page.setViewportSize({width,height:844});await page.emulateMedia({colorScheme:'light'});
  await page.goto('/');
  await expect(page.getByRole('heading',{name:/Make your next/})).toBeVisible();
  await expect(page.getByRole('button',{name:'Analyze resume',exact:true})).toBeDisabled();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.getByRole('button',{name:'Switch to dark theme'}).click();
  await expect(page.locator('.theme-root')).toHaveClass(/dark/);
  await page.reload();await expect(page.locator('.theme-root')).toHaveClass(/dark/);
  // Browser upload selection only; real PDF/DOCX processing is exercised by backend tests.
  await page.locator('input[type=file]').setInputFiles({name:'demo.docx',mimeType:'application/vnd.openxmlformats-officedocument.wordprocessingml.document',buffer:Buffer.from('selection test')});
  await expect(page.getByRole('button',{name:'Analyze resume',exact:true})).toBeEnabled();
  await page.getByRole('button',{name:'Remove file'}).click();
  await expect(page.getByRole('button',{name:'Analyze resume',exact:true})).toBeDisabled();
 });
}
