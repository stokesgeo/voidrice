// OpenBSD theme writes $XDG_CACHE_HOME/theme after repainting terminal palettes.
// Watch that state, not terminal input: xterm's OSC setters emit no appearance event.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export function watchDesktopTheme(file, apply, report) {
 let closed=false, parent, leaf, inode;
 const fail=error=>{if(!closed)report(error);};
 const reconcile=()=>{
  if(closed)return;
  try {
   const st=fs.statSync(file), key=`${st.dev}:${st.ino}`;
   if(key!==inode) {
    leaf?.close(); leaf=undefined; inode=undefined;
    leaf=fs.watch(file,reconcile);
    leaf.on('error',error=>{leaf?.close();leaf=undefined;inode=undefined;fail(error);});
    inode=key;
   }
   // A truncate/write can briefly be empty. Ignore it; the write event follows.
   const mode=fs.readFileSync(file,'utf8').trim();
   if(mode==='day'||mode==='night')apply(mode);
  } catch(error) {
   if(error.code!=='ENOENT')fail(error);
   else {leaf?.close();leaf=undefined;inode=undefined;}
  }
 };
 try {
  // Parent catches creation and atomic replacement; leaf catches in-place writes
  // on kqueue, where a directory watch alone does not report child-file writes.
  parent=fs.watch(path.dirname(file),(_event,name)=>{
   if(name===null||String(name)===path.basename(file))reconcile();
  });
  parent.on('error',fail);
 } catch(error) { fail(error); }
 reconcile();
 const ready=setImmediate(reconcile);
 return ()=>{closed=true;clearImmediate(ready);leaf?.close();parent?.close();};
}

// While a Vertrice theme is shown, follow the desktop's day/night (theme
// writes ~/.cache/theme). Choosing another theme in /settings stops it.
export default function desktopTheme(pi) {
 let stop;
 const close=()=>{stop?.();stop=undefined;};
 pi.on('session_start',(_event,ctx)=>{
  close();
  if(ctx.mode!=='tui'||!ctx.ui.theme.name.startsWith('vertrice'))return;
  let warned=false;
  const report=error=>{
   if(!warned){warned=true;ctx.ui.notify(`Desktop theme sync unavailable: ${error.message}`,'warning');}
  };
  stop=watchDesktopTheme(path.join(process.env.XDG_CACHE_HOME||path.join(os.homedir(),'.cache'),'theme'),mode=>{
   if(!ctx.ui.theme.name.startsWith('vertrice'))return;
   const name=`vertrice-${mode}`;
   if(ctx.ui.theme.name===name)return;
   const result=ctx.ui.setTheme(name);
   if(!result.success)report(new Error(result.error));
  },report);
 });
 pi.on('session_shutdown',close);
}
