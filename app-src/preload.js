const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('litMind', {
  openPDF:    (filename) => ipcRenderer.invoke('open-pdf', filename),
  closePDF:   ()         => ipcRenderer.invoke('close-pdf'),
  runUpdate:  (opts)     => ipcRenderer.invoke('run-update', opts),
  getApiKey:  ()         => ipcRenderer.invoke('get-api-key'),
  setApiKey:  (apiKey)   => ipcRenderer.invoke('set-api-key', apiKey),
  getDbFolder:()         => ipcRenderer.invoke('get-db-folder'),
  onUpdateLog:(cb)       => ipcRenderer.on('update-log', (_, data) => cb(data)),
  resumeUpdate:()        => ipcRenderer.send('resume-update'),
  abortUpdate: ()        => ipcRenderer.send('abort-update'),
  geminiChat:  (payload)   => ipcRenderer.invoke('gemini-chat', payload),
  getFullText: (filenames) => ipcRenderer.invoke('get-fulltext', filenames),
  getLibraries:  ()        => ipcRenderer.invoke('get-libraries'),
  saveLibraries: (data)    => ipcRenderer.invoke('save-libraries', data),
  removeDuplicate: (payload) => ipcRenderer.invoke('remove-duplicate', payload),
});
