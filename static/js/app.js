// AI Face Recognition Attendance System - Main JS Helper

document.addEventListener('DOMContentLoaded', function () {
    // 1. Hide Page Loader
    const loader = document.getElementById('loader-wrapper');
    if (loader) {
        setTimeout(() => {
            loader.style.opacity = 0;
            loader.style.visibility = 'hidden';
        }, 300);
    }

    // 2. Initialize Real-Time Clock
    initLiveClock();

    // 3. Theme Management (Light / Dark Mode)
    initThemeManager();

    // 4. Sidebar Responsive Toggle (Mobile)
    initSidebarToggle();
});

// Real-Time Clock Function
function initLiveClock() {
    const clockEl = document.getElementById('live-clock');
    const dateEl = document.getElementById('current-date');
    const dayEl = document.getElementById('current-day');

    if (!clockEl && !dateEl && !dayEl) return;

    function updateClock() {
        const now = new Date();
        
        // Time HH:MM:SS
        let hours = String(now.getHours()).padStart(2, '0');
        let minutes = String(now.getMinutes()).padStart(2, '0');
        let seconds = String(now.getSeconds()).padStart(2, '0');
        
        if (clockEl) {
            clockEl.textContent = `${hours}:${minutes}:${seconds}`;
        }

        // Date YYYY-MM-DD
        if (dateEl) {
            const year = now.getFullYear();
            const month = String(now.getMonth() + 1).padStart(2, '0');
            const date = String(now.getDate()).padStart(2, '0');
            dateEl.textContent = `${year}-${month}-${date}`;
        }

        // Day Name
        if (dayEl) {
            const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
            dayEl.textContent = days[now.getDay()];
        }
    }

    updateClock();
    setInterval(updateClock, 1000);
}

// Light/Dark Theme Manager
function initThemeManager() {
    const themeToggleBtn = document.getElementById('theme-toggle-btn');
    if (!themeToggleBtn) return;

    // Get theme from local storage or default to dark
    const currentTheme = localStorage.getItem('theme') || 'dark';
    document.documentElement.setAttribute('data-theme', currentTheme);
    updateThemeIcon(currentTheme);

    themeToggleBtn.addEventListener('click', function () {
        const activeTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = activeTheme === 'dark' ? 'light' : 'dark';
        
        document.documentElement.setAttribute('data-theme', newTheme);
        localStorage.setItem('theme', newTheme);
        updateThemeIcon(newTheme);
        
        // Post current theme preference to database setting if admin logged in
        fetch('/api/settings/theme', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ dark_mode: newTheme === 'dark' ? 1 : 0 })
        }).catch(err => console.log('Theme database update sync error:', err));
        
        showToast(`Switched to ${newTheme.toUpperCase()} mode`, 'info');
    });
}

function updateThemeIcon(theme) {
    const icon = document.querySelector('#theme-toggle-btn i');
    if (!icon) return;
    if (theme === 'light') {
        icon.className = 'fas fa-moon';
    } else {
        icon.className = 'fas fa-sun';
    }
}

// Mobile Sidebar toggle logic
function initSidebarToggle() {
    const toggleBtn = document.getElementById('mobile-sidebar-toggle');
    const sidebar = document.querySelector('.sidebar');
    
    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener('click', function () {
            sidebar.classList.toggle('open');
        });
        
        // Close sidebar if clicking outside on mobile
        document.addEventListener('click', function (event) {
            const isClickInside = sidebar.contains(event.target) || toggleBtn.contains(event.target);
            if (!isClickInside && sidebar.classList.contains('open')) {
                sidebar.classList.remove('open');
            }
        });
    }
}

// Toast Notifications helper (using SweetAlert2 if loaded, or simple fallback)
function showToast(message, icon = 'success') {
    if (typeof Swal !== 'undefined') {
        const Toast = Swal.mixin({
            toast: true,
            position: 'top-end',
            showConfirmButton: false,
            timer: 3000,
            timerProgressBar: true,
            background: document.documentElement.getAttribute('data-theme') === 'dark' ? '#1e1b4b' : '#ffffff',
            color: document.documentElement.getAttribute('data-theme') === 'dark' ? '#f8fafc' : '#0f172a',
            didOpen: (toast) => {
                toast.addEventListener('mouseenter', Swal.stopTimer)
                toast.addEventListener('mouseleave', Swal.resumeTimer)
            }
        });

        Toast.fire({
            icon: icon,
            title: message
        });
    } else {
        // Fallback custom HTML notification if Swal not defined
        console.log(`[Notification - ${icon}]: ${message}`);
        
        let container = document.getElementById('toast-fallback-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-fallback-container';
            container.style.position = 'fixed';
            container.style.bottom = '20px';
            container.style.right = '20px';
            container.style.zIndex = '9999';
            document.body.appendChild(container);
        }
        
        const toast = document.createElement('div');
        toast.className = `glass-card p-3 mb-2 animate__animated animate__fadeInUp`;
        toast.style.borderColor = icon === 'success' ? '#10b981' : (icon === 'error' ? '#ef4444' : '#22d3ee');
        toast.innerHTML = `<i class="fas ${icon === 'success' ? 'fa-check-circle text-success' : 'fa-info-circle text-info'} me-2"></i> ${message}`;
        container.appendChild(toast);
        
        setTimeout(() => {
            toast.classList.replace('animate__fadeInUp', 'animate__fadeOutDown');
            setTimeout(() => toast.remove(), 500);
        }, 3000);
    }
}

// Setup Charts via Chart.js
function setupDashboardCharts(weeklyData, monthlyData, deptData) {
    // Check if canvas elements exist
    const weeklyCtx = document.getElementById('weeklyChart');
    const monthlyCtx = document.getElementById('monthlyChart');
    const deptCtx = document.getElementById('deptChart');
    
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const gridColor = isDark ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.05)';
    const textColor = isDark ? '#94a3b8' : '#475569';

    if (weeklyCtx && weeklyData) {
        new Chart(weeklyCtx, {
            type: 'bar',
            data: {
                labels: weeklyData.labels,
                datasets: [
                    {
                        label: 'Present / Late',
                        data: weeklyData.present,
                        backgroundColor: 'rgba(34, 211, 238, 0.65)',
                        borderColor: '#22d3ee',
                        borderWidth: 1,
                        borderRadius: 5,
                    },
                    {
                        label: 'Absent',
                        data: weeklyData.absent,
                        backgroundColor: 'rgba(239, 68, 68, 0.5)',
                        borderColor: '#ef4444',
                        borderWidth: 1,
                        borderRadius: 5,
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: textColor, font: { family: 'Outfit' } } }
                },
                scales: {
                    x: { grid: { color: gridColor }, ticks: { color: textColor, font: { family: 'Outfit' } } },
                    y: { grid: { color: gridColor }, ticks: { color: textColor, font: { family: 'Outfit' }, stepSize: 1 } }
                }
            }
        });
    }

    if (monthlyCtx && monthlyData) {
        new Chart(monthlyCtx, {
            type: 'line',
            data: {
                labels: monthlyData.labels,
                datasets: [{
                    label: 'Attendance rate (%)',
                    data: monthlyData.rates,
                    borderColor: '#c084fc',
                    backgroundColor: 'rgba(192, 132, 252, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: '#c084fc',
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: textColor, font: { family: 'Outfit' } } }
                },
                scales: {
                    x: { grid: { color: gridColor }, ticks: { color: textColor, font: { family: 'Outfit' } } },
                    y: { min: 0, max: 100, grid: { color: gridColor }, ticks: { color: textColor, font: { family: 'Outfit' } } }
                }
            }
        });
    }

    if (deptCtx && deptData) {
        new Chart(deptCtx, {
            type: 'doughnut',
            data: {
                labels: deptData.labels,
                datasets: [{
                    data: deptData.student_counts,
                    backgroundColor: [
                        'rgba(59, 130, 246, 0.65)',
                        'rgba(192, 132, 252, 0.65)',
                        'rgba(34, 211, 238, 0.65)',
                        'rgba(16, 185, 129, 0.65)',
                        'rgba(245, 158, 11, 0.65)'
                    ],
                    borderColor: 'rgba(255, 255, 255, 0.1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { 
                        position: 'right',
                        labels: { color: textColor, font: { family: 'Outfit' } } 
                    }
                }
            }
        });
    }
}
