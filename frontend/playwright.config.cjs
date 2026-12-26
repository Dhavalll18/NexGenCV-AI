const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
 testDir: './tests', timeout: 30000, use: { baseURL: 'http://127.0.0.1:3000', browserName: 'chromium' },
 webServer: { command: 'npm run start -- -p 3000', url: 'http://127.0.0.1:3000', timeout: 60000, reuseExistingServer: false }
});
