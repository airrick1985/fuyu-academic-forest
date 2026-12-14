/* js/spa-router.js */
if (!window._spaRouterInitialized) {
    window._spaRouterInitialized = true;

    // 更新導航欄 active 狀態（在 SPA 導航後調用）
    function updateNavigationActive() {
        const currentPath = window.location.pathname.split('/').pop() || 'index.html';
        const finalPath = currentPath === '' ? 'index.html' : currentPath.split('#')[0];

        const navItems = document.querySelectorAll('.nav-item');
        const submenuItems = document.querySelectorAll('.submenu-item');
        let matchFound = false;

        // 清除所有 active
        navItems.forEach(item => item.classList.remove('active'));

        // 檢查 submenu 項
        submenuItems.forEach(item => {
            const link = item.querySelector('a')?.getAttribute('href');
            if (link === finalPath) {
                item.closest('.nav-item')?.classList.add('active');
                matchFound = true;
            }
        });

        // 檢查主導航項
        if (!matchFound) {
            navItems.forEach(item => {
                const linkEl = item.querySelector('.nav-link');
                if (linkEl) {
                    const href = linkEl.getAttribute('href');
                    if (href === finalPath && href !== '#') {
                        item.classList.add('active');
                    }
                }
            });
        }
    }

    window.spaNavigate = navigate;

    async function navigate(url) {
        // 取得加載覆蓋層（整個函數中重用）
        const loadingOverlay = document.getElementById('pwa-loading-overlay');

        try {
            // 顯示加載覆蓋層
            if (loadingOverlay) {
                loadingOverlay.classList.remove('hidden');
                console.log('[SPA Router] 顯示加載覆蓋層');
            }

            const response = await fetch(url);
            // 強制使用 UTF-8 解碼，避免繁體中文因編碼判斷錯誤而變成亂碼
            const buffer = await response.arrayBuffer();
            const html = new TextDecoder('utf-8').decode(buffer);

            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');

            // Update title
            document.title = doc.title;

            // Merge Stylesheets
            // 頁面特定的 CSS 文件總是需要重新加載（即使已存在）
            const pageSpecificCSSPatterns = ['brand.css', 'location.css', 'google-map.css', 'floor-plan.css', 'exterior-3d.css', 'public-3d.css', 'panorama.css', 'coming-soon.css', 'materials.css', 'construction.css', 'vr-house.css'];

            const existingLinks = Array.from(document.querySelectorAll('link[rel="stylesheet"]')).map(l => l.getAttribute('href'));
            const newLinks = doc.querySelectorAll('link[rel="stylesheet"]');

            newLinks.forEach(link => {
                const href = link.getAttribute('href');
                const isPageSpecific = pageSpecificCSSPatterns.some(pattern => href.includes(pattern));

                if (!existingLinks.includes(href) || isPageSpecific) {
                    // 移除舊的同名 CSS（如果存在）
                    if (isPageSpecific) {
                        // 使用更安全的方法查找舊的 CSS（避免 href 中的特殊字符問題）
                        const allLinks = document.querySelectorAll('link[rel="stylesheet"]');
                        allLinks.forEach(oldLink => {
                            if (oldLink.getAttribute('href') === href) {
                                oldLink.remove();
                                console.log(`[SPA Router] 移除舊的 CSS: ${href}`);
                            }
                        });
                    }

                    const newLink = document.createElement('link');
                    newLink.rel = 'stylesheet';
                    newLink.href = href;
                    document.head.appendChild(newLink);
                    console.log(`[SPA Router] 加載 CSS: ${href}`);
                }
            });

            // 保留 topbar（全局頂部導航）不讓它被替換
            const topbarRoot = document.getElementById('topbar-root');
            const topbarBackup = topbarRoot ? topbarRoot.cloneNode(true) : null;

            // Update body class and content
            document.body.className = doc.body.className;
            document.body.innerHTML = doc.body.innerHTML;

            // 修復圖片相對路徑 — 確保在 SPA 環境中能正確加載
            const images = document.querySelectorAll('img[src]');
            images.forEach(img => {
              let src = img.getAttribute('src');
              // 如果是相對路徑，補上完整的 URL（跳過 data URI 和絕對 URL）
              if (src && !src.startsWith('http') && !src.startsWith('/') && !src.startsWith('data:')) {
                // 保留 GitHub Pages 的站點子目錄，也適用於 Electron 的根目錄。
                const fullUrl = new URL(src, document.baseURI).href;
                img.setAttribute('src', fullUrl);
              }
            });
            console.log(`[SPA Router] 修復了 ${images.length} 個圖片路徑`);

            // 設置觀察器，監視新添加的 img 標籤並自動修復路徑
            if (!window._imgObserverSetup) {
              window._imgObserverSetup = true;
              const observer = new MutationObserver(mutations => {
                mutations.forEach(mutation => {
                  mutation.addedNodes.forEach(node => {
                    // 檢查新添加的 img 標籤
                    if (node.tagName === 'IMG') {
                      fixImagePath(node);
                    }
                    // 檢查新添加的節點中是否包含 img 標籤
                    if (node.querySelectorAll) {
                      node.querySelectorAll('img[src]').forEach(img => {
                        fixImagePath(img);
                      });
                    }
                  });
                  // 監視 src 屬性的改變
                  if (mutation.type === 'attributes' && mutation.target.tagName === 'IMG' && mutation.attributeName === 'src') {
                    fixImagePath(mutation.target);
                  }
                });
              });
              observer.observe(document.body, {
                childList: true,
                subtree: true,
                attributes: true,
                attributeFilter: ['src']
              });
            }

            function fixImagePath(img) {
              let src = img.getAttribute('src');
              // 跳過 data URI 和絕對 URL，只修復相對路徑
              if (src && !src.startsWith('http') && !src.startsWith('/') && !src.startsWith('data:')) {
                const fullUrl = new URL(src, document.baseURI).href;
                img.setAttribute('src', fullUrl);
                console.log(`[SPA Router] 修復圖片路徑: ${src} → ${fullUrl}`);
              }
            }

            // 恢復 topbar 到新頁面（確保常駐在頂部）
            if (topbarBackup) {
                const newTopbarRoot = document.getElementById('topbar-root');
                if (newTopbarRoot) {
                    // 用備份替換新的 topbar-root，保持 topbar 內容和全局狀態
                    newTopbarRoot.replaceWith(topbarBackup);
                } else {
                    // 新頁面沒有 topbar-root 時，在 body 開頭插入
                    document.body.insertBefore(topbarBackup, document.body.firstChild);
                }
            }

            // 更新導航欄高亮狀態（適應新頁面）
            updateNavigationActive();
            if (window._topbarScrollHandler) {
                window._topbarScrollHandler();
            }

            // 重新初始化動畫（如果頁面使用了 fade-in 動畫）
            // 延遲執行以確保 CSS 樣式表已加載完成
            if (window.initFadeInAnimations) {
                setTimeout(() => {
                    window.initFadeInAnimations();
                    console.log('[SPA Router] 已初始化 fade-in 動畫');
                }, 600);
            }

            // 重新初始化 Google Maps（如果頁面是 google-map.html）
            if (window.initializeGoogleMap && url.includes('google-map')) {
                // 等待 Google Maps API 非同步加載完成（loading="async"）
                // 需要更長的延遲以確保 google.maps 對象可用
                const waitForGoogleMaps = setInterval(() => {
                    if (window.google && window.google.maps) {
                        clearInterval(waitForGoogleMaps);
                        window.initializeGoogleMap();
                        console.log('[SPA Router] Google Maps 已加載，初始化地圖');
                    }
                }, 100);

                // 10 秒超時機制，防止無限等待
                setTimeout(() => {
                    clearInterval(waitForGoogleMaps);
                    if (!window.google?.maps) {
                        console.warn('[SPA Router] Google Maps 加載超時');
                    }
                }, 10000);
            }

            // 重新獲取加載覆蓋層（因為 innerHTML 替換後元素已更新）
            const newLoadingOverlay = document.getElementById('pwa-loading-overlay');

            // Re-evaluate scripts sequentially (external scripts must load before inline scripts run)
            // 追蹤已加載的外部腳本，避免重複加載
            const loadedScripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src);

            // 需要每次都重新加載的關鍵腳本（特定頁面的初始化庫或全局工具）
            const alwaysReloadScripts = ['topbar.js', 'pannellum.min.js', 'maps.googleapis.com', 'fireflies.js', 'brand-gallery.js'];

            const scripts = Array.from(document.body.querySelectorAll('script'));
            for (const oldScript of scripts) {
                const newScript = document.createElement('script');
                Array.from(oldScript.attributes).forEach(attr => newScript.setAttribute(attr.name, attr.value));

                if (oldScript.src) {
                    // 檢查是否需要每次都重新加載
                    const shouldAlwaysReload = alwaysReloadScripts.some(name => oldScript.src.includes(name));

                    if (!shouldAlwaysReload) {
                        // 跳過已加載的外部腳本（如 Google Maps API, topbar.js）
                        const scriptSrc = oldScript.src.split('?')[0]; // 移除查詢字串
                        const isAlreadyLoaded = loadedScripts.some(src => src.split('?')[0] === scriptSrc);

                        if (isAlreadyLoaded) {
                            console.log(`[SPA Router] 跳過已加載的腳本: ${oldScript.src}`);
                            oldScript.parentNode.removeChild(oldScript);
                            continue;
                        }
                    } else {
                        console.log(`[SPA Router] 重新加載關鍵腳本: ${oldScript.src}`);
                    }

                    // 外部腳本：等待載入完成後再繼續下一個
                    await new Promise((resolve, reject) => {
                        newScript.onload = () => {
                            console.log(`[SPA Router] 腳本加載成功: ${oldScript.src}`);
                            resolve();
                        };
                        newScript.onerror = () => {
                            console.error(`[SPA Router] 腳本加載失敗: ${oldScript.src}`);
                            reject(new Error(`Failed to load script: ${oldScript.src}`));
                        };
                        oldScript.parentNode.replaceChild(newScript, oldScript);
                    });
                } else {
                    // 內聯腳本：直接替換執行
                    if (oldScript.innerHTML) {
                        newScript.innerHTML = oldScript.innerHTML;
                    }
                    oldScript.parentNode.replaceChild(newScript, oldScript);
                }
            }

            // 清除可能殘留的滾動鎖定 (例如從 pano-page 或 lightbox 離開)
            document.documentElement.style.overflow = '';
            document.body.style.overflow = '';
            window.scrollTo(0, 0);

            // 延遲隱藏加載覆蓋層，確保 CSS 樣式表已完全加載
            // 增加延遲以確保頁面特定 CSS（如 brand.css）和動畫初始化有足夠的時間完成
            setTimeout(() => {
                const overlayToHide = document.getElementById('pwa-loading-overlay');
                if (overlayToHide) {
                    overlayToHide.classList.add('hidden');
                    console.log('[SPA Router] 隱藏加載覆蓋層');
                }
            }, 700);
        } catch (err) {
            console.error('SPA Navigation failed:', err);

            // 隱藏加載覆蓋層（失敗時也要隱藏）
            const errorOverlay = document.getElementById('pwa-loading-overlay');
            if (errorOverlay) {
                errorOverlay.classList.add('hidden');
            }

            // Fallback to normal navigation if fetch fails
            window.location.href = url;
        }
    }

    document.addEventListener('click', (e) => {
        const a = e.target.closest('a');
        if (
            a &&
            a.href &&
            a.origin === location.origin &&
            a.target !== '_blank' &&
            !a.getAttribute('href').startsWith('#')
        ) {
            e.preventDefault();
            // 從完整 URL 中提取路徑（移除基礎路徑前綴）
            const url = new URL(a.href);
            let pathname = url.pathname;

            // 處理 GitHub Pages 子路徑（移除 /fuyu-academic-forest 前綴）
            if (pathname.includes('/fuyu-academic-forest/')) {
                pathname = pathname.replace('/fuyu-academic-forest/', '');
            } else if (pathname.startsWith('/')) {
                pathname = pathname.substring(1);
            }

            history.pushState(null, '', pathname);
            navigate(a.href);
        }
    });

    window.addEventListener('popstate', () => {
        navigate(location.href);
    });
}
