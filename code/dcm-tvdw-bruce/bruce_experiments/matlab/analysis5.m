% Given coefficients and model definitions
a0 = 35.4355;
a1 = 2.6438;
b1 = 0.1685;
w = 0.1540;
p1 = 4.9664;
p2 = -71.0756;
p3 = 693.5479;
q1 = -28.6591;
q2 = 304.9039;
fourier_model = @(x) a0 + a1*cos(x*w) + b1*sin(x*w);
rat22_model = @(x) (p1.*x.^2 + p2.*x + p3) ./ (x.^2 + q1.*x + q2);

% Original data points
theta = [-15 -10 -5 0 5 10 15 20];  % Theta angles, horizontal axis
stride_length = [3.0 2.74 2.5 2.3 2.5 4.0 7.5 9.5]; % Stride length data points
com_height = [33.5 35.5 37.1 37.8 37.6 35.9 33.5 32.9]; % Center of mass height data points
fourier_error_percentages_up = [0.5 1	0.9 1.9	1 1	1 0.5]
fourier_error_percentages_down = [0.5 2 3	3 3	2 1 0.3]
rat22_error_percentages_up = [3 8 16 25	25 30 12 2]
rat22_error_percentages_down = [3 6 9 9 9 9 5 3]

% 计算傅立叶和有理模型的拟合值
fourier_fit_theta = fourier_model(theta);
rat22_fit_theta = rat22_model(theta);
residuals_fourier = com_height - fourier_fit_theta;
residuals_rat22 = stride_length - rat22_fit_theta;

% Calculate residuals (errors) and error rates
error_rate_fourier = abs(residuals_fourier) ./ com_height;  % Error in proportions
error_rate_rat22 = abs(residuals_rat22) ./ stride_length;    % Error in proportions
% Calculate error perentages
error_rate_fourier_percent = error_rate_fourier * 100;  % Convert to percentage
error_rate_rat22_percent = error_rate_rat22 * 100;      % Convert to percentage

% 根据每个 theta 点的误差百分比创建误差界限
fourier_upper_band = fourier_fit_theta .* (1 + fourier_error_percentages_up / 100);
fourier_lower_band = fourier_fit_theta .* (1 - fourier_error_percentages_down / 100);
rat22_upper_band = stride_length .* (1 + rat22_error_percentages_up / 100);
rat22_lower_band = stride_length .* (1 - rat22_error_percentages_down / 100);
% 创建更密集的 x 范围来平滑曲线和误差带
x_dense = linspace(min(theta)-1, max(theta)+1, 1000);

% 插值计算平滑的误差带曲线的上界和下界
fourier_upper_band_smooth = interp1(theta, fourier_upper_band, x_dense, 'pchip');
fourier_lower_band_smooth = interp1(theta, fourier_lower_band, x_dense, 'pchip');
rat22_upper_band_smooth = interp1(theta, rat22_upper_band, x_dense, 'pchip');
rat22_lower_band_smooth = interp1(theta, rat22_lower_band, x_dense, 'pchip');



% 开始绘图
figure;
hold on;

% Fill between the upper and lower bands for Fourier fit
yyaxis left;
fourier_error_fill = fill([x_dense, fliplr(x_dense)], [fourier_lower_band_smooth, fliplr(fourier_upper_band_smooth)], [0.2 0.2 0.2], 'FaceAlpha', 0.12, 'EdgeColor', 'none');
fourier_plot = plot(x_dense, fourier_model(x_dense), 'k-', 'LineWidth', 2);
scatter_com = scatter(theta, com_height, 'k', 'filled');
ylabel('Center of Mass Height (cm)', 'Color', 'k'); % 设置左侧Y轴颜色为黑
ylim([32,39.5]);
axLeft = gca;  % 获取左边的轴
axLeft.YColor = 'k';  % 设置左轴颜色为黑色
% Fill between the upper and lower bands for rational fit
yyaxis right;
rat_error_fill = fill([x_dense, fliplr(x_dense)], [rat22_lower_band_smooth, fliplr(rat22_upper_band_smooth)], 'r', 'FaceAlpha', 0.12, 'EdgeColor', 'none');
rat_plot = plot(x_dense, rat22_model(x_dense), 'r-', 'LineWidth', 2);
scatter_stride = scatter(theta, stride_length, 'r', 'filled');
hold on;
bar_width = 0.2;  % width of the bars
bar_fourier = bar(theta - 2.5*bar_width, error_rate_fourier_percent, bar_width, 'FaceColor','k' ,'FaceAlpha', 0.7);
hold on;
bar_rat = bar(theta + 2.5*bar_width, error_rate_rat22_percent, bar_width, 'FaceColor', 'r', 'FaceAlpha', 0.7);
ylabel('Stride Length (cm) / Error Rate (%)','Color','r'); % 设置右侧Y轴颜色为红
ylim([0, 10.6]);
axRight = gca;  % 获取右边的轴
axRight.YColor = 'k';  % 设置右轴颜色为红色


xlabel('convex-concave degree(°)');
%title('Fit Curves and Data Points with Error Bands');
legend([ scatter_com,scatter_stride,fourier_plot,rat_plot ,fourier_error_fill,rat_error_fill, bar_fourier,bar_rat],  'Com Height Points','Stride Height Points','VHS-Com Curve','VHS-Stride Curve','Com Band', 'Stride Band','Com Error Rate' ,'Stride Error Rate' , 'Location', 'northeast');
xlim([min(theta) - 2, max(theta) + 2]);
grid on;



% Adjust the figure appearance
set(gcf, 'Color', 'white'); % Set figure background color
set(gcf, 'Position', [100, 100, 700, 600]); % Change figure dimensions

% Automatically adjust the layout
subplot_adjusted = gcf;
subplot_adjusted.Position(4) = subplot_adjusted.Position(4) * 1.5; % Increase figure height