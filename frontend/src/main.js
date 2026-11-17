import { createApp } from 'vue'
import App from './App.vue'
import './style.css'
import sealUrl from './assets/parsu-seal.png'

// Ensure tab favicon uses the university seal (works in prod build hashes)
function setFavicon(href) {
  let link = document.querySelector("link[rel='icon']")
  if (!link) {
    link = document.createElement('link')
    link.rel = 'icon'
    document.head.appendChild(link)
  }
  link.type = 'image/png'
  link.href = href

  let apple = document.querySelector("link[rel='apple-touch-icon']")
  if (!apple) {
    apple = document.createElement('link')
    apple.rel = 'apple-touch-icon'
    document.head.appendChild(apple)
  }
  apple.href = href
}

setFavicon(sealUrl)

createApp(App).mount('#app')
