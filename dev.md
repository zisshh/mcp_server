# Development Notes - College Deadlines MCP Server

## Code to Remove/Modify Before Production

### Legacy Functions (Consider Deprecation)
1. **`set_session_cookie()` tool** - This is now deprecated in favor of automated login
   - Location: Line ~235 in college_deadlines_server.py
   - Reason: Manual cookie extraction no longer needed with automated login
   - Action: Keep for backwards compatibility but mark as deprecated

2. **`scrape_with_playwright()` function** - Old cookie-based scraping
   - Location: Line ~140 in college_deadlines_server.py  
   - Reason: Replaced by enhanced automated login flow
   - Action: Remove if not used elsewhere

### Production Security Considerations

#### Environment Variables Required
- `VTOP_USERNAME` - User's VTOP username (optional, can be set via tool)
- `VTOP_PASSWORD` - User's VTOP password (optional, can be set via tool)

#### Docker Production Deployment
```bash
# Set environment variables for automated login
docker run -e VTOP_USERNAME=your_username -e VTOP_PASSWORD=your_password college-deadlines-mcp
```

#### Security Hardening Checklist
- [ ] Ensure no credentials are logged in production
- [ ] Consider rate limiting for login attempts
- [ ] Monitor failed login attempts
- [ ] Regular security updates for Tesseract and dependencies

### Known Limitations
1. **macOS EventKit Integration** - Only works on macOS, gracefully fails on Linux
2. **Captcha Dependency** - Requires working Tesseract installation
3. **VTOP UI Changes** - May need updates if VTOP changes their interface

### Testing Notes
- Test with real VTOP credentials required
- Captcha solving accuracy depends on image quality
- Session timeouts vary by VTOP configuration

### Future Enhancements
- Consider implementing CalDAV for cross-platform reminders
- Add support for multiple VTOP campuses
- Implement captcha accuracy monitoring
- Add retry mechanisms for network issues