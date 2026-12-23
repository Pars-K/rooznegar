const vm = require('node:vm');
const fs = require('node:fs');
const assert = require('node:assert/strict');
function signal() {
  const callbacks = new Set();
  return {
    connect: fn => callbacks.add(fn),
    disconnect: fn => callbacks.delete(fn),
    emit: () => callbacks.forEach(fn => fn())
  };
}
for (const modern of [true,false]) {
  const journal=[];
  const prop=modern?'activeWindow':'activeClient';
  const activation=signal();
  const browser={caption:'ChatGPT', resourceClass:'firefox',captionChanged:signal()};
  const workspace={[prop]:browser,[modern?'windowActivated':'clientActivated']:activation};
  let timer;
  const context={
    workspace,
    QTimer:class {timeout=signal();start(){timer=this}},
    callDBus:(service,path,iface,method,app,title)=>journal.push([app,title])
  };
  vm.runInNewContext(fs.readFileSync('focus.js','utf8'),context);
  assert.equal(timer.interval,1000);
  browser.caption='Telegram Web';
  browser.captionChanged.emit();
  workspace[prop]={caption:'book.pdf',resourceClass:'okular',captionChanged:signal()};
  activation.emit();
  browser.captionChanged.emit();
  workspace[prop]=null;
  timer.timeout.emit();
  assert.deepEqual(journal,[['firefox','ChatGPT'],['firefox','Telegram Web'],['okular','book.pdf'],['','']]);
}
console.log('Focus mock passed for both workspace APIs.');
