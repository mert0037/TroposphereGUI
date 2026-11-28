% ARTU sample output: 2025-08-01 00:00 UTC.
% Azimuth: 0 degrees; outgoing elevation: 3 degrees.
zenith = [2.2400, 0.1344, 2.3744];
slant = [32.7695, 2.2767, 35.0462];
% Rows represent delay components; columns represent viewing directions.
delays = [zenith; slant]';
figure
bar(delays)
xticklabels({'Hydrostatic', 'Wet', 'Total'})
ylabel('Delay (m)')
legend('Zenith', 'Slant - 3 degrees', 'Location', 'northwest')
title('ARTU - Zenith and slant delays')
grid on
