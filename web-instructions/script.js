document.addEventListener('DOMContentLoaded', () => {
    // ==========================================
    // 1. Dark / Light Mode Theme Switching
    // ==========================================
    const themeToggle = document.getElementById('theme-toggle');
    const body = document.body;

    const savedTheme = localStorage.getItem('theme') || 'light-mode';
    body.className = savedTheme;

    themeToggle.addEventListener('click', () => {
        if (body.classList.contains('light-mode')) {
            body.classList.replace('light-mode', 'dark-mode');
            localStorage.setItem('theme', 'dark-mode');
        } else {
            body.classList.replace('dark-mode', 'light-mode');
            localStorage.setItem('theme', 'light-mode');
        }
    });

    // ==========================================
    // 2. Mobile Responsive Menu
    // ==========================================
    const mobileMenuToggle = document.getElementById('mobile-menu-toggle');
    const headerNav = document.querySelector('.header-nav');

    mobileMenuToggle.addEventListener('click', () => {
        headerNav.classList.toggle('mobile-open');
        const isOpen = headerNav.classList.contains('mobile-open');
        mobileMenuToggle.innerHTML = isOpen ? '<i class="fa-solid fa-xmark"></i>' : '<i class="fa-solid fa-bars"></i>';
    });

    document.querySelectorAll('.header-nav a').forEach(link => {
        link.addEventListener('click', () => {
            headerNav.classList.remove('mobile-open');
            mobileMenuToggle.innerHTML = '<i class="fa-solid fa-bars"></i>';
        });
    });

    // ==========================================
    // 3. Scroll Spy Navigation Highlight
    // ==========================================
    const sections = document.querySelectorAll('.content-section, .hero-section');
    const sidebarLinks = document.querySelectorAll('.sidebar-link');

    const observerOptions = {
        root: null,
        rootMargin: '0px',
        threshold: 0.3
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const id = entry.target.getAttribute('id');
                if (!id) return;
                
                sidebarLinks.forEach(link => {
                    link.classList.remove('active');
                    if (link.getAttribute('href') === `#${id}`) {
                        link.classList.add('active');
                    }
                });
            }
        });
    }, observerOptions);

    sections.forEach(section => observer.observe(section));

    // ==========================================
    // 4. Code Blocks Copy to Clipboard
    // ==========================================
    const copyButtons = document.querySelectorAll('.copy-btn');
    
    copyButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const container = btn.parentElement;
            const codeEl = container.querySelector('code');
            const textToCopy = codeEl.innerText;

            navigator.clipboard.writeText(textToCopy).then(() => {
                btn.classList.add('copied');
                btn.innerHTML = '<i class="fa-solid fa-check"></i>';
                
                setTimeout(() => {
                    btn.classList.remove('copied');
                    btn.innerHTML = '<i class="fa-regular fa-copy"></i>';
                }, 2000);
            }).catch(err => {
                console.error('Failed to copy text: ', err);
            });
        });
    });

    // ==========================================
    // 5. Evaluation Tab Switching
    // ==========================================
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabPanes = document.querySelectorAll('.tab-pane');

    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetTab = btn.getAttribute('data-tab');

            // Deactivate all
            tabButtons.forEach(b => b.classList.remove('active'));
            tabPanes.forEach(pane => pane.classList.remove('active'));

            // Activate current
            btn.classList.add('active');
            document.getElementById(targetTab).classList.add('active');
        });
    });

    // ==========================================
    // 6. Character Count Live Tracking
    // ==========================================
    const inputTextArea = document.getElementById('input-text');
    const charCounter = document.getElementById('input-length');

    inputTextArea.addEventListener('input', () => {
        const length = inputTextArea.value.length;
        charCounter.innerText = `${length.toLocaleString()} chars`;
    });

    // ==========================================
    // 7. Interactive PII Redactor & Live Dashboard
    // ==========================================
    const firstNames = ["Aarav", "Vihaan", "Aditya", "Sai", "Arjun", "Neha", "Priya", "Ananya", "Rohan", "Kabir", "Ishaan", "Riya", "Karan", "Diya", "Rahul", "Aanya"];
    const lastNames = ["Sharma", "Verma", "Patil", "Deshmukh", "Hegde", "Malvadkar", "Pansare", "Sen", "Jacob", "Tiwari", "Reddy", "Nair", "Joshi", "Bose", "Mehta"];
    const companies = ["Alpha Corp Private Limited", "TCS Ltd", "Infosys Limited", "Bhandary Metals LLP", "Dhaulagiri Family Trust", "KSH International Ltd", "Acme Industries", "Globex Corporation"];
    const streetNames = ["MG Road", "Brigade Road", "Park Street", "Senapati Bapat Road", "Link Road", "FC Road", "Kalyani Nagar"];
    const cityNames = ["Mumbai", "Pune", "Bangalore", "Delhi", "Hyderabad", "Chennai", "Kolkata"];

    let replacementCache = {};

    function getRandomItem(arr) {
        return arr[Math.floor(Math.random() * arr.length)];
    }

    function getCachedReplacement(original, category) {
        const cleanKey = original.toLowerCase().trim();
        if (replacementCache[cleanKey]) {
            return replacementCache[cleanKey];
        }

        let replacement = "";
        switch (category) {
            case "PERSON":
                replacement = `${getRandomItem(firstNames)} ${getRandomItem(lastNames)}`;
                break;
            case "EMAIL":
                replacement = `${getRandomItem(firstNames).toLowerCase()}@${getRandomItem(companies).split(' ')[0].toLowerCase()}.com`;
                break;
            case "PHONE":
                replacement = `+91 ${Math.floor(6000000000 + Math.random() * 3999999999)}`;
                break;
            case "COMPANY":
                replacement = getRandomItem(companies);
                break;
            case "ADDRESS":
                replacement = `${Math.floor(Math.random() * 200 + 1)}, ${getRandomItem(streetNames)}, ${getRandomItem(cityNames)} PIN-${Math.floor(400000 + Math.random() * 99999)}`;
                break;
            case "CREDIT_CARD":
                replacement = `4111-${Math.floor(1000 + Math.random() * 8999)}-${Math.floor(1000 + Math.random() * 8999)}-${Math.floor(1000 + Math.random() * 8999)}`;
                break;
            default:
                replacement = `[SYNTHETIC_${category}]`;
        }

        replacementCache[cleanKey] = replacement;
        return replacement;
    }

    const redactBtn = document.getElementById('redact-btn');
    const outputText = document.getElementById('output-text');
    const analyticsPanel = document.getElementById('analytics-panel');
    const redactedCountVal = document.getElementById('redacted-count-val');
    const speedVal = document.getElementById('speed-val');
    const gaugeIndicator = document.getElementById('gauge-indicator');
    const analyticsCategoryList = document.getElementById('analytics-category-list');

    redactBtn.addEventListener('click', () => {
        const startTime = performance.now();
        const text = inputTextArea.value;
        if (!text.trim()) {
            outputText.innerHTML = '<span style="color: var(--text-muted);">Please paste some text first...</span>';
            analyticsPanel.style.display = 'none';
            return;
        }

        // Gather checkmark flags
        const activeRedactors = {
            PERSON: document.getElementById('chk-person').checked,
            EMAIL: document.getElementById('chk-email').checked,
            PHONE: document.getElementById('chk-phone').checked,
            COMPANY: document.getElementById('chk-company').checked,
            ADDRESS: document.getElementById('chk-address').checked,
            CREDIT_CARD: document.getElementById('chk-card').checked
        };

        // Reset Cache
        replacementCache = {};

        // Patterns definition
        const patterns = [];

        if (activeRedactors.EMAIL) {
            patterns.push({
                category: "EMAIL",
                regex: /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g
            });
        }
        if (activeRedactors.PHONE) {
            patterns.push({
                category: "PHONE",
                regex: /\+?\b\d{1,4}[-.\s]?\d{2,5}[-.\s]?\d{3,5}[-.\s]?\d{3,5}\b|\b\d{5}\s\d{5}\b/g
            });
        }
        if (activeRedactors.CREDIT_CARD) {
            patterns.push({
                category: "CREDIT_CARD",
                regex: /\b(?:\d[ -]*?){13,16}\b/g
            });
        }

        // Address, Company, and Person patterns (heuristics)
        const companyHeuristics = /\b(?:[A-Z][a-zA-Z0-9]*\s+(?:&\s+|and\s+)?)+(?:Private\s+Limited|Limited|LLP|Corp|Corporation|Inc|Ltd|Company|Group|Trust)\b/g;
        const nameHeuristics = /\b(?!(?:Private|Limited|LLP|Corp|Corporation|Inc|Ltd|Company|Group|Trust|The|In|On|At|To|And|Or|If|Of|Is|He|She|It|Draft|Prospectus|Review|Compliance|Officer|Registered|Office|Board|Directors|Village|Road|Street|Lane|Chakan|Pune|Mumbai|Delhi|Bangalore|Chennai|India|Maharashtra|Avenue|Colony|Sector|Phase|Nagar)\b)[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}\b/g;
        const addressHeuristics = /\b\d{1,4}(?:\/\d{1,4})?,?\s+(?:[A-Za-z0-9.-]+\s+){0,4}(?:Road|Rd|Street|St|Lane|Ln|Avenue|Ave|Nagar|Colony|Chowk|Sector|Phase|Birdewadi|Chakan)\b(?:[\s,]+[A-Za-z0-9\s,.-]{1,80})?\b/g;

        if (activeRedactors.COMPANY) {
            patterns.push({ category: "COMPANY", regex: companyHeuristics });
        }
        if (activeRedactors.ADDRESS) {
            patterns.push({ category: "ADDRESS", regex: addressHeuristics });
        }
        if (activeRedactors.PERSON) {
            patterns.push({ category: "PERSON", regex: nameHeuristics });
        }

        // Collect matches
        let matches = [];
        patterns.forEach(pat => {
            let match;
            pat.regex.lastIndex = 0;
            while ((match = pat.regex.exec(text)) !== null) {
                if (!matches.some(m => m.start === match.index)) {
                    matches.push({
                        text: match[0],
                        start: match.index,
                        end: match.index + match[0].length,
                        category: pat.category
                    });
                }
            }
        });

        // Resolve overlaps
        matches.sort((a, b) => b.text.length - a.text.length);
        const resolvedMatches = [];
        matches.forEach(m => {
            const hasOverlap = resolvedMatches.some(res => {
                return (m.start >= res.start && m.start < res.end) || 
                       (m.end > res.start && m.end <= res.end);
            });
            if (!hasOverlap) {
                resolvedMatches.push(m);
            }
        });

        // Metrics counters
        const categoryCounts = {
            PERSON: 0,
            EMAIL: 0,
            PHONE: 0,
            COMPANY: 0,
            ADDRESS: 0,
            CREDIT_CARD: 0
        };

        // Sort descending to replace right-to-left
        resolvedMatches.sort((a, b) => b.start - a.start);

        // Perform replacement
        let resultHtml = text;
        resolvedMatches.forEach(m => {
            const replacement = getCachedReplacement(m.text, m.category);
            const prefix = resultHtml.substring(0, m.start);
            const suffix = resultHtml.substring(m.end);
            const highlightHtml = `<span class="highlight-redacted" title="Original: ${m.text}">${replacement}</span>`;
            resultHtml = prefix + highlightHtml + suffix;
            
            // Increment category counts
            if (categoryCounts[m.category] !== undefined) {
                categoryCounts[m.category]++;
            }
        });

        // Display results
        outputText.innerHTML = resultHtml;

        // Calculate performance timing
        const endTime = performance.now();
        const latency = Math.max(1, Math.round(endTime - startTime));
        const totalRedacted = resolvedMatches.length;

        // Render Statistics Dashboard
        analyticsPanel.style.display = 'flex';
        
        // Redacted count animation
        let count = 0;
        if (totalRedacted === 0) {
            redactedCountVal.innerText = '0';
        } else {
            const interval = setInterval(() => {
                count++;
                redactedCountVal.innerText = count;
                if (count >= totalRedacted) clearInterval(interval);
            }, 30);
        }

        // Latency
        speedVal.innerText = `${latency}ms`;

        // Circular Gauge Conic Gradient
        const fillPercentage = Math.min(100, Math.round(totalRedacted * 16.6)); // max out circle gauge around 6 redactions
        gaugeIndicator.style.background = `radial-gradient(closest-side, var(--bg-surface) 79%, transparent 80% 100%), conic-gradient(var(--primary) ${fillPercentage}%, var(--border-color) 0)`;

        // Load category pills list
        analyticsCategoryList.innerHTML = '';
        let addedStats = false;
        for (const [cat, num] of Object.entries(categoryCounts)) {
            if (num > 0) {
                const lowerCat = cat.toLowerCase().replace('_', '');
                const statPill = document.createElement('span');
                statPill.className = `category-stat-pill badge-${lowerCat}`;
                statPill.innerHTML = `${cat}: <strong>${num}</strong>`;
                analyticsCategoryList.appendChild(statPill);
                addedStats = true;
            }
        }

        if (!addedStats) {
            analyticsCategoryList.innerHTML = '<span style="font-size: 0.8rem; color: var(--text-muted);">No PII classes detected.</span>';
        }
    });
});
