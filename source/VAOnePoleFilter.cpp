#include "VAOnePoleFilter.h"
//MAKE FASTER AND REMOVE BRANCHING FOR DIFFERENT TYPES
CVAOnePoleFilter::CVAOnePoleFilter(void)
{
	// init
	m_dAlpha = 1.0;
	m_dBeta = 0.0;
	m_dZ1 = 0.0;

	m_dGamma = 1.0;
	m_dDelta = 0.0;
	m_dEpsilon = 0.0;
	m_da0 = 1.0;
	m_dFeedback = 0.0;

	// always set the default!
	m_uFilterType = LPF1;

	wd = 2 * pi*m_dFc;
	T = 1 / m_dSampleRate;
	wa = (2 / T)*tan(wd*T / 2);
	g = wa * T / 2;

	// flush
	reset();
}

CVAOnePoleFilter::~CVAOnePoleFilter(void)
{
}

// recalc coeffs
void CVAOnePoleFilter::updateFilter()
{
	// base class does modulation, changes m_fFc
	CFilter::update();

	wd = 2 * pi*m_dFc;
	T = 1 / m_dSampleRate;
	wa = (2 / T)*tan(wd*T / 2);
	g = wa * T / 2;

	m_dAlpha = g/(1.0 + g);
}

// do the filter
double CVAOnePoleFilter::doFilter(double xn)
{
	// return xn if filter not supported
	////edited 9-24-2019 rogue syntax
	
	if(m_uFilterType != LPF1 && m_uFilterType != HPF1)
		return xn;
	
	// for diode filter support
	xn = xn*m_dGamma + m_dFeedback + m_dEpsilon*getFeedbackOutput();
	
	// calculate v(n)
	vn = (m_da0*xn - m_dZ1)*m_dAlpha;

	// form LP output
	lpf = vn + m_dZ1;

	// update memory
	m_dZ1 = vn + lpf;

	// do the HPF
	////edited 9-24-2019 rogue syntax
	double hpf = xn - lpf;

	if(m_uFilterType == LPF1)
		return lpf;
	else if(m_uFilterType == HPF1)
		return hpf;

	return xn; // never reached (checked above); C4715: every path returns a value


	/* OLD CODE
	// calculate v(n)
	double vn = (xn - m_dZ1)*m_dAlpha;

	// form LP output
	double lpf = vn + m_dZ1;

	// update memory
	m_dZ1 = vn + lpf;

	// do the HPF
	double hpf = xn - lpf;

	if(m_uFilterType == LPF1)
		return lpf;
	else if(m_uFilterType == HPF1)
		return hpf;

	return xn; // should never get here
	*/
}


