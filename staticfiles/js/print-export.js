/**
 * Print & Export Module
 * Provides comprehensive print functionality and CSV export for all page data
 * Captures ALL visible field data including forms, tables, cards, and detail views
 */
const PrintExport = (function() {
    'use strict';

    /**
     * Triggers the browser print dialog
     */
    function print() {
        // Convert all Chart.js canvases to images for printing
        convertCanvasesToImages().then(() => {
            // Check if receipt modal is open - if so, print the receipt only
            const receiptModal = document.getElementById('receiptModal');
            const isReceiptModalOpen = receiptModal && receiptModal.classList.contains('active');

            if (isReceiptModalOpen) {
                console.log('Receipt modal is open - printing fee receipt');
                // Add print class for fee receipt
                document.body.classList.add('printing-fee-receipt');
                document.documentElement.classList.add('printing-fee-receipt');
                // Add active class to ensure modal visibility
                receiptModal.classList.add('active');

                setTimeout(() => {
                    window.print();

                    // Remove classes after print dialog closes
                    setTimeout(() => {
                        document.body.classList.remove('printing-fee-receipt');
                        document.documentElement.classList.remove('printing-fee-receipt');
                        restoreCanvases();
                    }, 100);
                }, 100);
                return;
            }

            // Check if we're on the fee summary/fee collection page and no student is selected
            const hasStudentDataLoaded = document.body.classList.contains('student-data-loaded');

            // Check if student summary panel exists
            const studentSummaryPanel = document.getElementById('studentSummaryPanel');
            const studentDuePanel = document.getElementById('studentDuePanel');

            // Debug logging
            console.log('PrintExport.print() called');
            console.log('hasStudentDataLoaded:', hasStudentDataLoaded);
            console.log('studentSummaryPanel exists:', !!studentSummaryPanel);
            console.log('studentDuePanel exists:', !!studentDuePanel);

            // If we have a student panel but no student data loaded, prevent printing
            if ((studentSummaryPanel || studentDuePanel) && !hasStudentDataLoaded) {
                console.log('Blocking print - no student selected');
                alert('Please search for and select a student before printing.');
                restoreCanvases();
                return;  // Stop here - don't print
            }

            // If we're on a fee page with student data, temporarily hide empty elements
            if ((studentSummaryPanel || studentDuePanel) && hasStudentDataLoaded) {
                // Temporarily hide elements with default values before printing
                const elementsToHide = [];

                // Hide finance cards with ₹0 values
                document.querySelectorAll('.finance-card-value').forEach(el => {
                    if (el.textContent.includes('₹0') || el.textContent.includes('0')) {
                        el.closest('.finance-card').style.setProperty('print-display', 'none', 'important');
                        elementsToHide.push(el.closest('.finance-card'));
                    }
                });

                // Hide empty cards/tables
                document.querySelectorAll('.card').forEach(card => {
                    const tbody = card.querySelector('tbody');
                    if (tbody && tbody.children.length === 0) {
                        card.style.setProperty('print-display', 'none', 'important');
                        elementsToHide.push(card);
                    }
                });

                console.log('Temporarily hid', elementsToHide.length, 'empty elements before print');

                // Print
                window.print();

                // Restore elements after print
                setTimeout(() => {
                    elementsToHide.forEach(el => {
                        el.style.removeProperty('print-display');
                    });
                    restoreCanvases();
                    console.log('Restored elements after print');
                }, 500);

                return;
            }

            console.log('Allowing print');
            window.print();

            // Restore canvases after print dialog closes
            setTimeout(() => {
                restoreCanvases();
            }, 500);
        });
    }

    /**
     * Converts all canvas elements to images for printing
     * Returns a Promise that resolves when conversion is complete
     */
    function convertCanvasesToImages() {
        return new Promise((resolve) => {
            const canvases = document.querySelectorAll('canvas');
            let convertedCount = 0;
            const totalCanvases = canvases.length;

            if (totalCanvases === 0) {
                console.log('No canvases found to convert');
                resolve();
                return;
            }

            console.log(`Converting ${totalCanvases} canvases to images for printing`);

            canvases.forEach((canvas, index) => {
                // Skip if already converted
                if (canvas.dataset.convertedToImage === 'true') {
                    convertedCount++;
                    if (convertedCount === totalCanvases) {
                        console.log('All canvases already converted');
                        resolve();
                    }
                    return;
                }

                try {
                    // Force Chart.js to render if it exists
                    if (window.Chart && canvas.chart) {
                        canvas.chart.update();
                    }

                    // Small delay to ensure rendering is complete
                    setTimeout(() => {
                        try {
                            // Create image from canvas
                            const dataUrl = canvas.toDataURL('image/png', 1.0);
                            const img = document.createElement('img');
                            img.src = dataUrl;
                            img.style.cssText = canvas.style.cssText;
                            img.style.width = canvas.style.width || canvas.width + 'px';
                            img.style.height = canvas.style.height || canvas.height + 'px';
                            img.style.maxWidth = '100%';
                            img.style.height = 'auto';
                            img.className = canvas.className;
                            img.dataset.originalCanvas = 'true';

                            // Store original canvas for restoration
                            canvas.dataset.originalCanvasData = dataUrl;
                            canvas.dataset.convertedToImage = 'true';

                            // Replace canvas with image
                            canvas.parentNode.insertBefore(img, canvas);
                            canvas.style.display = 'none';

                            console.log(`Converted canvas ${index + 1}/${totalCanvases}`);
                            convertedCount++;

                            if (convertedCount === totalCanvases) {
                                console.log('All canvases converted successfully');
                                resolve();
                            }
                        } catch (e) {
                            console.warn(`Failed to convert canvas ${index + 1}:`, e);
                            convertedCount++;
                            if (convertedCount === totalCanvases) {
                                resolve();
                            }
                        }
                    }, 100);
                } catch (e) {
                    console.warn(`Error processing canvas ${index + 1}:`, e);
                    convertedCount++;
                    if (convertedCount === totalCanvases) {
                        resolve();
                    }
                }
            });
        });
    }

    /**
     * Restores original canvas elements after printing
     */
    function restoreCanvases() {
        const images = document.querySelectorAll('img[data-original-canvas="true"]');
        console.log(`Restoring ${images.length} canvases`);
        
        images.forEach(img => {
            const canvas = img.previousElementSibling;
            if (canvas && canvas.tagName === 'CANVAS') {
                canvas.style.display = '';
                canvas.dataset.convertedToImage = 'false';
                img.remove();
            }
        });
    }

    /**
     * Exports all page data as CSV file
     */
    function exportCSV() {
        const data = collectAllPageData();
        if (!data || data.length === 0) {
            alert('No data available to export on this page.');
            return;
        }
        const csv = generateComprehensiveCSV(data);
        const filename = generateFilename();
        downloadCSV(csv, filename);
    }

    /**
     * Collects ALL visible data from the page
     * @returns {Array} Array of data sections with labels and values
     */
    function collectAllPageData() {
        const allData = [];

        // Get the main content area
        const contentArea = document.querySelector('main, .main-content, .content, .content-area, #app, .app-container');
        if (!contentArea) return allData;

        // 1. Extract all tables
        const tables = contentArea.querySelectorAll('table.table, table');
        tables.forEach((table, tableIndex) => {
            const tableData = extractCompleteTableData(table, tableIndex);
            if (tableData && tableData.length > 0) {
                allData.push({
                    type: 'table',
                    title: getTableTitle(table, tableIndex),
                    data: tableData
                });
            }
        });

        // 2. Extract all card-based data (stats, finance, info cards)
        const cardData = extractAllCardData(contentArea);
        if (cardData && cardData.length > 0) {
            allData.push({
                type: 'cards',
                title: 'Summary',
                data: cardData
            });
        }

        // 3. Extract all form field data
        const formData = extractAllFormData(contentArea);
        if (formData && formData.length > 0) {
            allData.push({
                type: 'fields',
                title: 'Details',
                data: formData
            });
        }

        // 4. Extract detail view data (key-value pairs)
        const detailData = extractAllDetailData(contentArea);
        if (detailData && detailData.length > 0) {
            allData.push({
                type: 'details',
                title: 'Information',
                data: detailData
            });
        }

        // 5. Extract list/timeline data
        const listData = extractAllListData(contentArea);
        if (listData && listData.length > 0) {
            allData.push({
                type: 'list',
                title: 'Items',
                data: listData
            });
        }

        // 6. Extract any remaining text content from cards and sections
        const textData = extractAllTextData(contentArea);
        if (textData && textData.length > 0) {
            allData.push({
                type: 'text',
                title: 'Additional Information',
                data: textData
            });
        }

        return allData;
    }

    /**
     * Extracts complete data from a table including all headers and rows
     * Excludes Actions columns and action button cells
     */
    function extractCompleteTableData(table, index) {
        const result = [];

        // Get headers from thead and identify Actions column indices
        const thead = table.querySelector('thead');
        let headers = [];
        let actionsColumnIndices = [];

        if (thead) {
            const headerRows = thead.querySelectorAll('tr');
            headerRows.forEach((headerRow, rowIdx) => {
                const thElements = Array.from(headerRow.querySelectorAll('th'));
                const rowHeaders = [];

                thElements.forEach((th, colIdx) => {
                    const headerText = th.textContent.trim().toLowerCase();
                    // Check if this is an Actions column
                    if (headerText === 'actions' || headerText === 'action' ||
                        headerText === 'action(s)' || headerText === 'actions(s)' ||
                        headerText === '操作' || headerText === '动作') {
                        actionsColumnIndices.push(colIdx);
                    }
                    rowHeaders.push(th.textContent.trim());
                });

                headers.push(rowHeaders);
            });
        }

        // Get all data rows from tbody
        const tbody = table.querySelector('tbody');
        if (tbody) {
            const rows = tbody.querySelectorAll('tr');
            rows.forEach(row => {
                const rowData = [];
                const cells = row.querySelectorAll('td, th');

                cells.forEach((cell, cellIdx) => {
                    // Skip if this column is identified as Actions column
                    if (actionsColumnIndices.includes(cellIdx)) {
                        return;
                    }

                    let cellValue = '';

                    // Check for checkbox
                    const checkbox = cell.querySelector('input[type="checkbox"]');
                    if (checkbox) {
                        cellValue = checkbox.checked ? 'Yes' : 'No';
                    }
                    // Check for select/radio
                    else if (cell.querySelector('select') || cell.querySelector('input[type="radio"]')) {
                        const selected = cell.querySelector('option:checked') || cell.querySelector('input[type="radio"]:checked');
                        cellValue = selected ? selected.textContent.trim() : cell.querySelector('select')?.value || '';
                    }
                    // Check for badge/status
                    else if (cell.querySelector('.badge, .status-badge, .tag')) {
                        cellValue = cell.querySelector('.badge, .status-badge, .tag').textContent.trim();
                    }
                    // Check for action buttons - skip cells that only contain buttons
                    else if (cell.querySelector('.btn, button, a[href*="edit"], a[href*="delete"], a[href*="view"]')) {
                        // Check if cell contains only buttons/links
                        const clonedCell = cell.cloneNode(true);
                        clonedCell.querySelectorAll('.btn, button, a, .btn-icon, i').forEach(el => el.remove());
                        cellValue = clonedCell.textContent.trim();

                        // If no text content after removing buttons, skip this cell entirely
                        if (!cellValue) {
                            return;
                        }
                    }
                    // Regular text content
                    else {
                        cellValue = cell.textContent.trim();
                    }

                    // Clean up common patterns
                    cellValue = cellValue.replace(/\s+/g, ' ').trim();
                    rowData.push(cellValue);
                });

                if (rowData.length > 0 && rowData.some(cell => cell !== '')) {
                    result.push(rowData);
                }
            });
        }

        // If no tbody, try getting rows directly from table
        if (result.length === 0) {
            const rows = table.querySelectorAll('tr');
            rows.forEach(row => {
                const rowData = [];
                const cells = row.querySelectorAll('td, th');

                cells.forEach((cell, cellIdx) => {
                    // Skip Actions columns
                    if (actionsColumnIndices.includes(cellIdx)) {
                        return;
                    }
                    rowData.push(cell.textContent.trim());
                });

                if (rowData.length > 0 && rowData.some(cell => cell !== '')) {
                    result.push(rowData);
                }
            });
        }

        // Prepend headers if available, filtering out Actions columns
        if (headers.length > 0) {
            // Use the last header row as the main headers
            const mainHeaders = headers[headers.length - 1].filter((_, idx) => !actionsColumnIndices.includes(idx));
            result.unshift(mainHeaders);
        }

        return result;
    }

    /**
     * Gets a descriptive title for a table
     */
    function getTableTitle(table, index) {
        // Check for card-title or h3 in parent card
        const parentCard = table.closest('.card');
        if (parentCard) {
            const title = parentCard.querySelector('.card-title, h3, h2, h4');
            if (title) return title.textContent.trim();
        }

        // Check for caption
        const caption = table.querySelector('caption');
        if (caption) return caption.textContent.trim();

        return `Table ${index + 1}`;
    }

    /**
     * Extracts all card-based data (stats, finance, summary cards)
     */
    function extractAllCardData(container) {
        const result = [];

        const cardSelectors = [
            '.stats-card', '.stat-card', '.finance-card', '.summary-card',
            '.info-card', '.metric-card', '.data-card',
            '[class*="-card"]', '[class*="Card"]'
        ];

        const cards = container.querySelectorAll(cardSelectors.join(', '));

        cards.forEach(card => {
            // Skip if card is inside another card we already processed
            if (card.closest('.card') && card.closest('.card') !== card) {
                const parentCard = card.closest('.card');
                if (parentCard && parentCard !== card && result.length > 0) {
                    return;
                }
            }

            const label = card.querySelector('.stats-card-label, .finance-card-label, .card-label, .stat-label, .label, [class*="-label"]')?.textContent?.trim() || '';
            const value = card.querySelector('.stats-card-value, .finance-card-value, .card-value, .stat-value, .value, [class*="-value"]')?.textContent?.trim() || '';

            // If no specific label/value structure, get all text content
            if (!label && !value) {
                const text = card.textContent.trim();
                if (text && text.length > 0 && text.length < 200) {
                    result.push([text, '']);
                }
            } else if (label || value) {
                result.push([label, value]);
            }
        });

        return result;
    }

    /**
     * Extracts all form field data from the page
     */
    function extractAllFormData(container) {
        const result = [];

        // Find all form groups or field containers
        const formGroups = container.querySelectorAll('.form-group, .field-group, .input-group, [class*="form-"], .detail-row, .info-row');

        formGroups.forEach(group => {
            // Skip if inside a modal
            if (group.closest('.modal')) return;

            const label = group.querySelector('label, .field-label, .detail-label, .info-label');
            let labelText = '';
            let valueText = '';

            if (label) {
                labelText = label.textContent.trim().replace('*', '').replace(':', '');
            }

            // Try to get value from various input types
            const input = group.querySelector('input[type="text"], input[type="email"], input[type="tel"], input[type="number"], input[type="date"], select, textarea');
            const readonly = group.querySelector('input[readonly], .form-control[readonly], .field-value, .detail-value, .info-value, .value-text');

            if (readonly && !input) {
                valueText = readonly.textContent.trim();
            } else if (input) {
                if (input.tagName === 'SELECT') {
                    valueText = input.options[input.selectedIndex]?.textContent || input.value || '';
                } else {
                    valueText = input.value || '';
                }
            }

            // Check for checkbox
            const checkbox = group.querySelector('input[type="checkbox"]');
            if (checkbox) {
                valueText = checkbox.checked ? 'Yes' : 'No';
            }

            // Check for radio group
            const radio = group.querySelector('input[type="radio"]:checked');
            if (radio) {
                valueText = radio.parentElement.textContent.trim();
            }

            // If no input found, try to get value from text content after label
            if (!valueText) {
                const groupClone = group.cloneNode(true);
                if (label) groupClone.querySelector('label')?.remove();
                valueText = groupClone.textContent.trim().replace(/\s+/g, ' ');
            }

            if (labelText || valueText) {
                result.push([labelText, valueText]);
            }
        });

        return result;
    }

    /**
     * Extracts detail view data (key-value pairs from various structures)
     */
    function extractAllDetailData(container) {
        const result = [];

        // Find all detail rows, info items, etc.
        const detailItems = container.querySelectorAll(
            '.detail-item, .info-item, .data-row, .field-row, .property-row, ' +
            'tr:not(:has(th)):not(:has(.btn)), ' +
            '.key-value, .info-group, .detail-group'
        );

        detailItems.forEach(item => {
            // Skip if in table already processed
            if (item.closest('table')) return;

            const label = item.querySelector('.detail-label, .info-label, .field-label, .key, .property, .label, dt');
            const value = item.querySelector('.detail-value, .info-value, .field-value, .value, .data, dd');

            if (label && value) {
                result.push([label.textContent.trim(), value.textContent.trim()]);
            }
        });

        // Also try definition lists (dl/dt/dd)
        const dls = container.querySelectorAll('dl');
        dls.forEach(dl => {
            if (dl.closest('table')) return;
            const dts = dl.querySelectorAll('dt');
            const dds = dl.querySelectorAll('dd');
            dts.forEach((dt, i) => {
                if (dds[i]) {
                    result.push([dt.textContent.trim(), dds[i].textContent.trim()]);
                }
            });
        });

        return result;
    }

    /**
     * Extracts list/timeline data
     */
    function extractAllListData(container) {
        const result = [];

        const lists = container.querySelectorAll(
            '.audit-timeline, .timeline, .list-container, .item-list, ' +
            '[class*="list"], [class*="timeline"]'
        );

        lists.forEach(list => {
            if (list.closest('table') || list.closest('.modal')) return;

            const items = list.querySelectorAll(':scope > div, :scope > li, .item, .timeline-item, .list-item, .notification-item');
            items.forEach(item => {
                const itemData = extractListItemData(item);
                if (itemData && Object.keys(itemData).some(k => itemData[k])) {
                    result.push(itemData);
                }
            });
        });

        return result;
    }

    /**
     * Extracts data from a single list item
     */
    function extractListItemData(item) {
        return {
            title: item.querySelector('.item-title, h1, h2, h3, h4, h5, h6, .title, .notification-title')?.textContent?.trim() || '',
            subtitle: item.querySelector('.item-subtitle, .subtitle, .description, p, .notification-message')?.textContent?.trim() || '',
            date: item.querySelector('.item-date, .date, .timestamp, .time, .notification-time')?.textContent?.trim() || '',
            status: item.querySelector('.badge, .status, .item-status, .tag')?.textContent?.trim() || '',
            metadata: item.querySelector('.item-metadata, .metadata, .meta, .info')?.textContent?.trim() || ''
        };
    }

    /**
     * Extracts remaining text data from cards and sections
     */
    function extractAllTextData(container) {
        const result = [];

        // Find all cards that haven't been processed
        const cards = container.querySelectorAll('.card, .panel, .section');
        cards.forEach(card => {
            if (card.closest('table') || card.closest('.modal')) return;

            const title = card.querySelector('.card-title, h1, h2, h3, h4, h5, h6');
            const body = card.querySelector('.card-body, .panel-body, .section-body, .body');

            if (title && body) {
                const titleText = title.textContent.trim();
                const bodyText = body.textContent.trim().replace(/\s+/g, ' ');
                if (bodyText && bodyText.length > 0 && bodyText.length < 500) {
                    result.push([titleText, bodyText]);
                }
            }
        });

        return result;
    }

    /**
     * Generates comprehensive CSV from all collected data
     */
    function generateComprehensiveCSV(allData) {
        let csv = '﻿'; // BOM for Excel UTF-8 compatibility
        let rowNum = 0;

        allData.forEach(section => {
            // Add section header
            csv += escapeCSV(`=== ${section.title} ===`) + '\n';
            rowNum++;

            if (section.type === 'table') {
                // Table data - rows are already arrays
                section.data.forEach(row => {
                    csv += row.map(cell => escapeCSV(cell)).join(',') + '\n';
                    rowNum++;
                });
            } else if (section.type === 'list') {
                // List data - objects with properties
                if (section.data.length > 0) {
                    // Add headers from first item
                    const headers = Object.keys(section.data[0]);
                    csv += headers.map(h => escapeCSV(h.charAt(0).toUpperCase() + h.slice(1))).join(',') + '\n';
                    rowNum++;

                    // Add rows
                    section.data.forEach(item => {
                        csv += headers.map(h => escapeCSV(String(item[h] || ''))).join(',') + '\n';
                        rowNum++;
                    });
                }
            } else {
                // Key-value pairs (cards, fields, details)
                section.data.forEach(([label, value]) => {
                    csv += escapeCSV(label) + ',' + escapeCSV(value) + '\n';
                    rowNum++;
                });
            }

            // Add blank line between sections
            csv += '\n';
            rowNum++;
        });

        return csv;
    }

    /**
     * Escapes a value for CSV format
     */
    function escapeCSV(value) {
        if (value === null || value === undefined) {
            return '';
        }
        const str = String(value).replace(/"/g, '""').replace(/\n/g, ' ').replace(/\r/g, '');
        if (str.includes(',') || str.includes('"') || str.includes('\n')) {
            return `"${str}"`;
        }
        return str;
    }

    /**
     * Generates filename for CSV download
     */
    function generateFilename() {
        const pathParts = window.location.pathname.split('/').filter(Boolean);
        const pageName = pathParts[pathParts.length - 1] || pathParts[pathParts.length - 2] || 'data';
        const timestamp = new Date().toISOString().slice(0, 10).replace(/-/g, '-');
        const time = new Date().toISOString().slice(11, 19).replace(/:/g, '-');
        return `${pageName}-export-${timestamp}_${time}.csv`;
    }

    /**
     * Downloads CSV file
     */
    function downloadCSV(csv, filename) {
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(link.href);
    }

    // Public API
    return {
        print: print,
        exportCSV: exportCSV,
        init: function() {
            console.log('[PrintExport] Module initialized - comprehensive data extraction ready');
        }
    };
})();

// Auto-initialize when DOM is ready
if (typeof document !== 'undefined') {
    document.addEventListener('DOMContentLoaded', () => {
        PrintExport.init();
    });
}
