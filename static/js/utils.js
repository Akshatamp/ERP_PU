const Utils = {
    // Format date string to display format
    formatDate(dateStr) {
        if (!dateStr) return '-';
        const d = new Date(dateStr);
        return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
    },

    // Format datetime
    formatDateTime(dtStr) {
        if (!dtStr) return '-';
        const d = new Date(dtStr);
        return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) +
               ' ' + d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
    },

    // Format time string (HH:MM:SS or HH:MM)
    formatTime(timeStr) {
        if (!timeStr) return '-';
        const [hours, minutes] = timeStr.split(':');
        if (hours === undefined || minutes === undefined) return '-';
        const h = parseInt(hours, 10);
        const m = parseInt(minutes, 10);
        const ampm = h >= 12 ? 'PM' : 'AM';
        const h12 = h % 12 || 12;
        return `${h12}:${minutes.toString().padStart(2, '0')} ${ampm}`;
    },

    // Format currency (INR)
    formatCurrency(amount) {
        if (amount === null || amount === undefined) return '₹0.00';
        return '₹' + Number(amount).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },

    // Format percentage
    formatPercentage(value, decimals = 1) {
        if (value === null || value === undefined) return '0%';
        return Number(value).toFixed(decimals) + '%';
    },

    // Format number with commas
    formatNumber(num) {
        if (num === null || num === undefined) return '0';
        return Number(num).toLocaleString('en-IN');
    },

    // Resolve a media/attachment file URL to a usable absolute URL.
    // DRF FileFields serialize to an absolute URL when the request is in the
    // serializer context, so we must NOT blindly prepend the origin again.
    resolveMediaUrl(url) {
        if (!url) return '';
        if (/^https?:\/\//i.test(url)) return url;
        return window.location.origin + url;
    },

    // Format bytes to human readable format
    formatBytes(bytes) {
        if (!bytes || bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    },

    // Get query parameter
    getParam(name) {
        return new URLSearchParams(window.location.search).get(name);
    },

    // Show alert/toast
    showToast(message, type = 'info') {
        // Remove existing toasts
        document.querySelectorAll('.toast').forEach(t => t.remove());

        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerHTML = `
            <span class="toast-message">${message}</span>
            <button class="toast-close" onclick="this.parentElement.remove()">×</button>
        `;
        document.body.appendChild(toast);

        setTimeout(() => toast.classList.add('toast-show'), 10);
        setTimeout(() => {
            toast.classList.remove('toast-show');
            setTimeout(() => toast.remove(), 300);
        }, 4000);
    },

    // Show centered popup modal (for important messages)
    showPopup(title, message, details = null, type = 'info') {
        const modal = document.getElementById('globalPopupModal');
        const icon = document.getElementById('globalPopupIcon');
        const heading = document.getElementById('globalPopupHeading');
        const msg = document.getElementById('globalPopupMessage');
        const detailsDiv = document.getElementById('globalPopupDetails');
        const closeBtn = document.getElementById('globalPopupCloseBtn');

        // Set icon based on type
        const icons = {
            'success': '<i class="fas fa-check-circle" style="color: #10b981;"></i>',
            'error': '<i class="fas fa-times-circle" style="color: #ef4444;"></i>',
            'warning': '<i class="fas fa-exclamation-triangle" style="color: #f59e0b;"></i>',
            'danger': '<i class="fas fa-exclamation-circle" style="color: #ef4444;"></i>',
            'info': '<i class="fas fa-info-circle" style="color: #3b82f6;"></i>'
        };
        icon.innerHTML = icons[type] || icons['info'];

        // Set heading and message
        heading.textContent = title;
        msg.textContent = message;

        // Handle details
        if (details) {
            if (typeof details === 'string') {
                detailsDiv.innerHTML = details;
            } else if (Array.isArray(details)) {
                let html = '<ul style="margin: 10px 0 0 20px; padding: 0; max-height: 150px; overflow-y: auto;">';
                details.slice(0, 10).forEach(item => {
                    html += `<li style="margin-bottom: 4px;">${item}</li>`;
                });
                html += '</ul>';
                if (details.length > 10) {
                    html += `<p style="margin-top: 8px; color: var(--text-secondary); font-size: 12px;">... and ${details.length - 10} more</p>`;
                }
                detailsDiv.innerHTML = html;
            } else {
                detailsDiv.innerHTML = '';
            }
            detailsDiv.style.display = 'block';
        } else {
            detailsDiv.style.display = 'none';
        }

        // Show modal
        modal.classList.add('active');
    },

    // Close global popup modal
    closePopup() {
        document.getElementById('globalPopupModal').classList.remove('active');
    },

    // Show confirmation dialog
    confirm(message) {
        return new Promise((resolve) => {
            const overlay = document.createElement('div');
            overlay.className = 'confirm-overlay';
            overlay.innerHTML = `
                <div class="confirm-box">
                    <p class="confirm-message">${message}</p>
                    <div class="confirm-actions">
                        <button class="btn btn-secondary" id="confirm-cancel">Cancel</button>
                        <button class="btn btn-danger" id="confirm-ok">Confirm</button>
                    </div>
                </div>
            `;
            document.body.appendChild(overlay);

            overlay.querySelector('#confirm-ok').onclick = () => { overlay.remove(); resolve(true); };
            overlay.querySelector('#confirm-cancel').onclick = () => { overlay.remove(); resolve(false); };
            overlay.onclick = (e) => { if (e.target === overlay) { overlay.remove(); resolve(false); } };
        });
    },

    // Show loading spinner in a container
    showLoading(containerId) {
        const container = document.getElementById(containerId);
        if (container) {
            container.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>Loading...</p></div>';
        }
    },

    // Show error in a container
    showError(containerId, message, retryCallback) {
        const container = document.getElementById(containerId);
        if (container) {
            container.innerHTML = `
                <div class="error-container">
                    <div class="error-icon">⚠️</div>
                    <p class="error-message">${message}</p>
                    ${retryCallback ? '<button class="btn btn-primary" onclick="window.retryFetch()">Retry</button>' : ''}
                </div>
            `;
            if (retryCallback) {
                window.retryFetch = retryCallback;
            }
        }
    },

    // Debounce function
    debounce(func, wait = 300) {
        let timeout;
        return function executedFunction(...args) {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    },

    // Get status badge HTML
    getStatusBadge(status) {
        const statusColors = {
            'active': 'success', 'completed': 'success', 'approved': 'success', 'published': 'success',
            'paid': 'success', 'pass': 'success', 'promoted': 'success', 'evaluated': 'success',
            'enrolled': 'success',
            'in_progress': 'primary', 'submitted': 'primary', 'verified': 'primary', 'processed': 'primary',
            'scheduled': 'primary', 'draft': 'secondary', 'pending': 'warning', 'upcoming': 'warning',
            'partially_paid': 'warning', 'partial': 'warning', 'atkt': 'warning', 'applied': 'warning',
            'admitted': 'warning',
            'inactive': 'secondary', 'cancelled': 'secondary', 'rejected': 'danger', 'failed': 'danger',
            'detained': 'danger', 'withdrawn': 'danger', 'terminated': 'danger', 'resigned': 'danger',
            'not_submitted': 'danger', 'absent': 'danger', 'not_assigned': 'secondary',
            'late': 'info', 'open': 'info', 'on_hold': 'info',
        };
        const color = statusColors[status] || 'secondary';
        const label = status.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        return `<span class="badge badge-${color}">${label}</span>`;
    },

    // Build pagination controls
    renderPagination(containerId, currentPage, totalPages, onPageChange) {
        const container = document.getElementById(containerId);
        if (!container || totalPages <= 1) {
            if (container) container.innerHTML = '';
            return;
        }

        let html = '<div class="pagination">';
        html += `<button class="page-btn" ${currentPage <= 1 ? 'disabled' : ''} onclick="${onPageChange}(${currentPage - 1})">‹ Prev</button>`;

        const maxVisible = 5;
        let startPage = Math.max(1, currentPage - Math.floor(maxVisible / 2));
        let endPage = Math.min(totalPages, startPage + maxVisible - 1);
        if (endPage - startPage < maxVisible - 1) {
            startPage = Math.max(1, endPage - maxVisible + 1);
        }

        if (startPage > 1) {
            html += `<button class="page-btn" onclick="${onPageChange}(1)">1</button>`;
            if (startPage > 2) html += '<span class="page-dots">...</span>';
        }

        for (let i = startPage; i <= endPage; i++) {
            html += `<button class="page-btn ${i === currentPage ? 'active' : ''}" onclick="${onPageChange}(${i})">${i}</button>`;
        }

        if (endPage < totalPages) {
            if (endPage < totalPages - 1) html += '<span class="page-dots">...</span>';
            html += `<button class="page-btn" onclick="${onPageChange}(${totalPages})">${totalPages}</button>`;
        }

        html += `<button class="page-btn" ${currentPage >= totalPages ? 'disabled' : ''} onclick="${onPageChange}(${currentPage + 1})">Next ›</button>`;
        html += '</div>';
        container.innerHTML = html;
    },

    // Escape HTML to prevent XSS
    escapeHtml(str) {
        if (!str) return '';
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    },

    // Show centered enrollment success popup
    showEnrollmentSuccessModal(count = 1, studentName = '', notificationIds = []) {
        // Remove existing modal if any
        const existingModal = document.getElementById('enrollmentSuccessModal');
        if (existingModal) existingModal.remove();

        const ids = Array.isArray(notificationIds) ? notificationIds.filter(Boolean) : [];

        const message = studentName
            ? `<strong>${studentName}</strong> has been successfully enrolled and their record has been created.`
            : `${count} student(s) have been successfully enrolled and their records have been created.`;

        const whatsappButton = ids.length > 0
            ? `<button class="btn btn-whatsapp" style="margin-left: 8px;" onclick="Utils.sendEnrollmentWhatsApp([${ids.join(',')}], this)">
                    <i class="fab fa-whatsapp"></i> Send WhatsApp
               </button>`
            : '';

        const modalHtml = `
            <div class="modal" id="enrollmentSuccessModal" style="display: flex;">
                <div class="modal-content modal-sm" style="text-align: center; padding: 30px; max-width: 420px;">
                    <div style="font-size: 60px; color: #28a745; margin-bottom: 20px;">
                        <i class="fas fa-check-circle"></i>
                    </div>
                    <h2 style="margin: 0 0 15px 0; color: #28a745;">Enrollment Successful!</h2>
                    <p style="color: #666; margin-bottom: 25px;">${message}</p>
                    <button class="btn btn-primary" onclick="document.getElementById('enrollmentSuccessModal').remove();">
                        <i class="fas fa-check"></i> OK
                    </button>
                    ${whatsappButton}
                </div>
            </div>
        `;

        // Add modal to body
        const modalContainer = document.createElement('div');
        modalContainer.innerHTML = modalHtml;
        document.body.appendChild(modalContainer.firstElementChild);

        // Auto-remove after 8 seconds (WhatsApp window)
        setTimeout(() => {
            const modal = document.getElementById('enrollmentSuccessModal');
            if (modal) modal.remove();
        }, 8000);
    },

    // Send the freshly-created enrollment notifications over WhatsApp
    async sendEnrollmentWhatsApp(ids, button) {
        const btn = button;
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

        let sent = 0;
        let failed = 0;
        const errors = [];
        for (const id of ids) {
            try {
                const res = await Api.post(`/notifications/${id}/send-whatsapp/`);
                sent += res?.sent || 1;
            } catch (error) {
                failed += 1;
                errors.push(error?.data?.error || error?.detail || 'send failed');
            }
        }

        const modal = document.getElementById('enrollmentSuccessModal');
        if (modal) modal.remove();

        if (failed === 0) {
            alert(`Enrollment WhatsApp sent to ${sent} recipient(s).`);
        } else {
            alert(`${sent} sent, ${failed} failed. ${errors.join('; ')}`);
        }
    },

    // Set max date to today for date inputs (for DOB, join dates, etc.)
    setMaxDateForPastDates(inputIdsOrSelectors = []) {
        const today = new Date().toISOString().split('T')[0];

        // Default selectors for common DOB fields
        const defaultSelectors = [
            '#date_of_birth',
            '#convertDob',
            'input[name="date_of_birth"]'
        ];

        const selectors = [...defaultSelectors, ...inputIdsOrSelectors];

        selectors.forEach(selector => {
            document.querySelectorAll(selector).forEach(input => {
                input.setAttribute('max', today);
            });
        });
    },

    // Show dual-option delete modal (Temporary vs Permanent delete)
    // Returns: 'temporary', 'permanent', or null (cancelled)
    confirmDeleteType(itemName, itemType = 'item') {
        return new Promise((resolve) => {
            // Remove existing modal if any
            const existingModal = document.getElementById('deleteTypeModal');
            if (existingModal) existingModal.remove();

            // Check if user is super admin for permanent delete option
            const isSuperAdmin = typeof Auth !== 'undefined' && Auth.hasRole('super_admin');

            const overlay = document.createElement('div');
            overlay.id = 'deleteTypeModal';
            overlay.className = 'confirm-overlay';
            overlay.innerHTML = `
                <div class="confirm-box" style="max-width: 480px;">
                    <h3 style="margin-bottom: 16px; color: var(--primary);">Delete ${itemType}</h3>
                    <p style="margin-bottom: 20px;">Are you sure you want to delete <strong>${Utils.escapeHtml(itemName)}</strong>?</p>
                    <p style="margin-bottom: 20px; color: var(--text-secondary);">Choose delete option:</p>
                    <div style="display: flex; flex-direction: column; gap: 12px; margin-bottom: 20px;">
                        <button class="btn btn-warning temp-delete-btn" style="width: 100%;">
                            <i class="fas fa-pause"></i> Temporary Delete (Soft Delete)
                        </button>
                        <p style="font-size: 12px; color: var(--text-secondary); margin: 0;">Deactivates the record. Can be reactivated later.</p>
                        ${isSuperAdmin ? `
                        <button class="btn btn-danger perm-delete-btn" style="width: 100%;">
                            <i class="fas fa-trash"></i> Permanent Delete (Hard Delete)
                        </button>
                        <p style="font-size: 12px; color: var(--text-secondary); margin: 0;">Completely removes the record. Cannot be undone.</p>
                        ` : `
                        <div style="text-align: center; padding: 10px; background: var(--hover-bg); border-radius: 4px; margin-top: 10px;">
                            <span style="font-size: 12px; color: var(--text-secondary);">
                                <i class="fas fa-lock"></i> Permanent delete is only available to Super Admin
                            </span>
                        </div>
                        `}
                    </div>
                    <div class="confirm-actions">
                        <button class="btn btn-secondary cancel-delete-btn">Cancel</button>
                    </div>
                </div>
            `;
            document.body.appendChild(overlay);

            // Event listeners
            overlay.querySelector('.cancel-delete-btn').onclick = () => {
                overlay.remove();
                resolve(null);
            };

            overlay.querySelector('.temp-delete-btn').onclick = () => {
                overlay.remove();
                resolve('temporary');
            };

            if (isSuperAdmin) {
                overlay.querySelector('.perm-delete-btn').onclick = () => {
                    overlay.remove();
                    resolve('permanent');
                };
            }

            overlay.onclick = (e) => {
                if (e.target === overlay) {
                    overlay.remove();
                    resolve(null);
                }
            };
        });
    }
};
