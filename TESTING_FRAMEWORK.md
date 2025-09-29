# Testing Framework for College Deadlines MCP Server

This document describes the comprehensive testing framework added to the college deadlines MCP server for systematic tool validation and debugging.

## Overview

The testing framework consists of three new MCP tools that provide comprehensive testing capabilities:

1. **`validate_prerequisites`** - System-wide prerequisite validation
2. **`tool_health_check`** - Individual tool health monitoring
3. **`test_tool_sequence`** - Complete tool sequence testing in dependency order

## Tools Description

### 1. validate_prerequisites

**Purpose**: Check all system prerequisites before running other tools.

**Usage**:
```python
result = await validate_prerequisites()
```

**Checks**:
- Python environment (version, availability)
- Node.js environment (Node.js and npm versions)
- Browser installations (Python and Node.js Playwright)
- Extensions (VIBoot and CapMonster availability)
- Credential system (file access and write permissions)

**Returns**: Structured JSON with:
- `success`: Overall validation status
- `overall_status`: "pass", "partial", "fail", or "error"
- `checks`: Detailed results for each category
- `recommendations`: Actionable recommendations for fixing issues

### 2. tool_health_check

**Purpose**: Perform health checks on individual tools with detailed diagnostics.

**Usage**:
```python
# Check all tools
result = await tool_health_check()

# Check specific tool
result = await tool_health_check(tool_name="whoami")
```

**Features**:
- Tests tools by category (diagnostic, browser, credential, vtop, data, integration)
- Performance metrics (execution time tracking)
- Detailed error analysis
- Capability verification without side effects

**Returns**: Structured JSON with:
- `success`: Overall health status
- `results`: Detailed results by tool/category
- `performance_metrics`: Timing information
- `recommendations`: Performance and error recommendations

### 3. test_tool_sequence

**Purpose**: Test all MCP tools in logical dependency order with comprehensive reporting.

**Usage**:
```python
result = await test_tool_sequence()
```

**Test Phases**:
1. **Basic Diagnostics**: `whoami`, `credential_status`
2. **Browser Infrastructure**: `browser_diagnostic`, `install_browsers_all`
3. **Credential Management**: `set_credentials`, `credential_roundtrip`
4. **VTOP Functionality**: `check_extensions`, `login_to_vtop`, `fetch_digital_assignments`
5. **Data Processing**: `list_all_assignments`, `due_today`
6. **Integration Features**: `create_reminders_batch`

**Features**:
- Tests tools in dependency order
- Distinguishes between required and optional tests
- Skips tests that require real credentials or specific environments
- Comprehensive reporting with phase-by-phase results

**Returns**: Structured JSON with:
- `success`: Overall sequence success
- `overall_status`: "pass", "partial", "fail", or "error"
- `sequence_results`: Detailed results for each phase
- `summary`: Test statistics (total, passed, failed, skipped)
- `recommendations`: Specific recommendations for failures

## Tool Categories

The framework organizes tools into logical categories:

- **diagnostic**: Basic system diagnostics
- **browser**: Browser installation and management
- **credential**: Credential storage and retrieval
- **vtop**: VTOP-specific functionality
- **data**: Data processing and filtering
- **integration**: External integrations (Apple Reminders)

## Usage Recommendations

### For Initial Setup
1. Run `validate_prerequisites` first to check system requirements
2. Use recommendations to install missing dependencies
3. Run `test_tool_sequence` to verify complete functionality

### For Debugging Issues
1. Use `tool_health_check` with specific tool names to isolate problems
2. Check performance metrics to identify slow operations
3. Use the detailed error information for troubleshooting

### For Continuous Monitoring
1. Run `tool_health_check` periodically to monitor system health
2. Use `validate_prerequisites` before major operations
3. Run `test_tool_sequence` after system changes

## Integration with Existing Tools

The testing framework integrates seamlessly with existing diagnostic tools:

- Uses existing `whoami`, `credential_status`, `browser_diagnostic` tools
- Leverages the credential management system for testing
- Respects the existing browser installation infrastructure
- Works with the Node.js automation scripts

## Error Handling

The framework includes robust error handling:

- Graceful handling of missing dependencies
- Safe testing that doesn't modify production data
- Clear error messages with actionable recommendations
- Performance monitoring to detect slow operations

## Security Considerations

- Uses dummy credentials for testing credential roundtrips
- Skips tests requiring real credentials unless explicitly available
- Doesn't expose sensitive information in test results
- Maintains the same security principles as the main application

## Example Output

```json
{
  "success": true,
  "overall_status": "pass",
  "checks": {
    "python_environment": {
      "status": "pass",
      "version": "3.11.5",
      "issues": []
    },
    "nodejs_environment": {
      "status": "pass",
      "node_version": "v20.5.1",
      "npm_version": "9.8.0",
      "issues": []
    }
    // ... more check results
  },
  "recommendations": [
    "All prerequisites satisfied! You can proceed with VTOP automation."
  ]
}
```

This testing framework provides comprehensive validation capabilities while maintaining the security and reliability standards of the college deadlines MCP server.