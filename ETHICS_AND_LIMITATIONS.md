# ⚖️ Ethics & Limitations

## Responsible AI & Transparency

---

## 🔍 System Limitations

### 1. **TEMPO Daytime-Only Observations**

**Limitation**: TEMPO operates in the visible/UV spectrum and requires sunlight.

- **Impact**: No air quality observations during nighttime hours (~8pm-8am local time)
- **Coverage Gap**: Approximately 50% of the day
- **User Impact**: Nighttime pollution events (e.g., rush hour, industrial emissions) may be missed

**Mitigation**:
- Ground station data fills nighttime gaps where available
- System clearly indicates "last observation time" in UI
- Forecasts extend 6 hours ahead to cover evening periods

---

### 2. **Cloud Interference**

**Limitation**: Satellite instruments cannot penetrate clouds.

- **Impact**: Retrievals degraded or unavailable during cloudy conditions
- **Quality Flags**: TEMPO L2 products include cloud fraction and quality indicators
- **Data Gaps**: Persistent cloud cover can create multi-hour data gaps

**Mitigation**:
- Spatial interpolation from nearby clear-sky observations
- Ground station data provides cloud-independent measurements
- Quality flags from TEMPO used to filter unreliable retrievals (in production)

---

### 3. **Ground Truth Reporting Lag**

**Limitation**: AirNow ground stations report with ~1-hour delay.

- **Impact**: "Real-time" data is actually T-1 hour
- **User Expectation**: May misalign with actual current conditions
- **Forecast Baseline**: Predictions start from slightly stale data

**Mitigation**:
- Clearly label observation timestamps in UI
- Use TEMPO (near real-time) as primary source when available
- Accept 1-hour lag as inherent limitation of ground monitoring network

---

### 4. **Model Prediction Uncertainty**

**Limitation**: ML models have inherent prediction error.

- **Current RMSE**: ±6-10 µg/m³ for PM2.5 predictions
- **Uncertainty at High Values**: Greater absolute error at elevated PM2.5 levels
- **Spatial Uncertainty**: Higher error in areas with sparse observations

**Mitigation**:
- Display prediction uncertainty bounds (future enhancement)
- Conservative safety thresholds (err on side of caution)
- Model retraining with incoming data to improve accuracy
- Baseline comparison shows 40% improvement over persistence forecast

---

### 5. **Spatial Coverage Bias**

**Limitation**: Better data coverage in urban areas vs. rural regions.

- **Urban Advantage**: Dense ground station networks in cities
- **Rural Gap**: Sparse monitoring, reliance on satellite extrapolation
- **Equity Concern**: Less accurate forecasts for rural/underserved communities

**Mitigation**:
- Explicitly note coverage gaps in documentation
- Satellite data (TEMPO) provides uniform spatial sampling
- Future: prioritize expansion to underserved regions
- Acknowledge and communicate uncertainty levels by region

---

### 6. **Mock Data in Demo Mode**

**Limitation**: Default system uses simulated data, not real observations.

- **Realism**: Physics-based simulation, but not actual measurements
- **Judge Evaluation**: May not reflect true TEMPO retrieval characteristics
- **Production Readiness**: Real API stubs included but require credentials

**Mitigation**:
- Clear labeling: "Demo Mode" indicator in UI
- Deterministic seeding for reproducible demonstrations
- Complete guide for real API integration (TODO_REAL_API.md)
- Real API code tested with sample credentials

---

## ⚕️ Health & Safety Considerations

### Advisory Nature of Outputs

**AirFlow provides informational recommendations, not medical advice.**

- Outputs should inform personal decisions, not replace professional consultation
- Users with respiratory conditions should consult healthcare providers
- Safety thresholds based on EPA guidelines but may not suit all individuals

### Mask Recommendations

**Mask guidance is general and may not apply to all users.**

- N95 mask fit and effectiveness vary by individual
- Proper mask usage training not provided by system
- Sensitive groups (children, elderly, respiratory patients) should seek medical guidance

### Route Safety Assessments

**Route analysis is based on straight-line interpolation.**

- Actual routes may differ (roads, terrain, local sources)
- Microclimates and local emissions not captured
- Users should exercise personal judgment and caution

---

## 🔒 Data Privacy & Security

### Personal Information

**AirFlow does not collect personally identifiable information (PII).**

- No user accounts or login required
- No location tracking or storage
- No health information collected
- Anonymous usage analytics only (if implemented)

### Location Data

**User locations are processed locally and not stored.**

- Forecast requests (lat/lon) are ephemeral
- Route analysis calculations performed server-side but not logged
- No persistent storage of user coordinates

### API Keys & Credentials

**Real API credentials are user-managed.**

- Users responsible for securing their own NASA Earthdata / AirNow keys
- Environment variables (.env) should not be committed to version control
- Production deployment should use secrets management (e.g., AWS Secrets Manager)

---

## 🌍 Environmental Justice & Equity

### Coverage Disparities

We acknowledge that air quality monitoring infrastructure is not equally distributed:

- **Urban areas**: Dense sensor networks, better coverage
- **Rural areas**: Sparse monitoring, higher uncertainty
- **Low-income communities**: Often lack nearby monitoring stations despite higher pollution exposure

### Addressing Inequity

**Our Approach**:
1. Use satellite data (TEMPO) to provide uniform spatial coverage
2. Clearly communicate uncertainty levels by region
3. Future: Community sensor integration to fill gaps
4. Advocate for expansion of monitoring infrastructure to underserved areas

---

## 🧠 Algorithmic Transparency

### Model Explainability

**Random Forest Model**:
- Feature importance scores available (see Impact panel)
- Most important features: NO₂ (32%), O₃ (28%), lat/lon (25%), hour (15%)
- Non-linear relationships captured but less interpretable than linear models

**Future Enhancements**:
- SHAP values for individual predictions
- Partial dependence plots for feature effects
- Model audit trail for debugging

### Bias Detection

**Potential Biases**:
- Training data may over-represent certain times/locations
- Urban bias in ground truth labels
- Temporal bias (daylight hours over-represented)

**Monitoring**:
- Continuous evaluation of model performance across regions
- Stratified metrics by time of day, location type, pollution level
- Regular retraining to adapt to new data distributions

---

## 📉 Known Failure Modes

### 1. **Wildfire Events**

- Extreme PM2.5 spikes may exceed training data range
- Model may underpredict during major smoke events
- **Mitigation**: Include wildfire detection layer (future enhancement)

### 2. **Rapid Meteorological Changes**

- Sudden wind shifts can transport pollution faster than forecast update rate
- **Mitigation**: Integrate weather forecast data (planned)

### 3. **Local Emission Sources**

- Point sources (factories, construction) not captured by 2×2km satellite resolution
- **Mitigation**: Ground station fusion + community reporting (future)

### 4. **Data Outages**

- API downtime or network failures prevent updates
- **Mitigation**: Graceful degradation to last known good data + clear user messaging

---

## 🎯 Use Case Boundaries

### Appropriate Uses

✅ Personal health planning (when to exercise outdoors)  
✅ Commute route selection  
✅ Public awareness and education  
✅ Research and analysis  
✅ Policy advocacy (demonstrate need for clean air action)

### Inappropriate Uses

❌ Medical diagnosis or treatment decisions  
❌ Legal evidence without expert validation  
❌ Autonomous vehicle navigation (requires certified sensors)  
❌ Emergency response (requires real-time certified data)  
❌ Regulatory compliance (requires EPA-certified monitoring)

---

## 🔄 Continuous Improvement

### User Feedback

We encourage users to report:
- Inaccurate predictions vs. actual conditions
- User interface issues or confusing messaging
- Suggestions for improved transparency
- Accessibility concerns

### Model Updates

- Models retrained weekly with new data (production)
- Performance metrics published in Impact panel
- Version control for model tracking
- Rollback capability if performance degrades

---

## 📜 Compliance & Standards

### EPA Air Quality Index (AQI)

- AQI calculations follow EPA standard methodology (40 CFR Part 58)
- Breakpoints and category definitions align with EPA guidelines
- Conservative rounding (err towards stricter categories)

### NASA Data Usage

- TEMPO data accessed via NASA Earthdata with proper attribution
- Compliance with NASA Earth Science Division Data and Information Policy
- Open sharing of derived products under MIT license

### Accessibility

- WCAG 2.1 Level AA target (in progress)
- Color-blind friendly palette (tested with simulators)
- Keyboard navigation support
- Screen reader compatibility (partial, improving)

---

## 🤝 Responsible Disclosure

### Security Vulnerabilities

If you discover a security issue, please:
1. **Do not** publicly disclose until patched
2. Email: [security contact]
3. Provide details: reproduction steps, impact assessment
4. Allow 90 days for patching before public disclosure

### Data Issues

If you find errors in data or algorithms:
1. Open a GitHub issue with details
2. Include screenshots, timestamps, and expected vs. actual behavior
3. We commit to responding within 7 days

---

## 📊 Transparency Report

### Model Performance (Weekly)

Published in UI Impact panel:
- RMSE, MAE, R² on rolling 7-day window
- Performance stratified by:
  - Time of day (morning, afternoon, evening)
  - Location type (urban, suburban, rural)
  - Pollution level (good, moderate, unhealthy)

### Data Quality

- Percentage of observations flagged for low quality
- Temporal coverage (% of hours with data)
- Spatial coverage (grid cells with observations)

---

## 🌟 Ethical Commitments

We commit to:

1. **Transparency**: Clearly communicate limitations and uncertainties
2. **Equity**: Prioritize expansion to underserved communities
3. **Privacy**: No collection of personally identifiable information
4. **Safety**: Conservative health thresholds, erring on side of caution
5. **Accountability**: Regular audits of model performance and bias
6. **Open Source**: MIT license enables community scrutiny and contribution
7. **Responsible Development**: Continuous improvement based on user feedback

---

## 📚 References

- EPA Air Quality Index Guide: https://www.airnow.gov/aqi/
- TEMPO Mission Overview: https://tempo.si.edu/
- WHO Air Quality Guidelines: https://www.who.int/news-room/feature-stories/detail/what-are-the-who-air-quality-guidelines
- CDC Air Pollution and Health: https://www.cdc.gov/air/default.htm

---

## 📞 Contact

For questions about ethics, limitations, or responsible use:
- **GitHub Issues**: [Link to issues]
- **Technical Documentation**: TECHNICAL_README.md
- **API Integration**: TODO_REAL_API.md

---

**Last Updated**: 2025-10-05  
**Version**: 1.0  
**Review Cycle**: Quarterly

**AirFlow is committed to responsible AI development for public health.**
