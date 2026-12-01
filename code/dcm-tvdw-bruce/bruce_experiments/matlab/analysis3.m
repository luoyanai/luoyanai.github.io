% 数据准备和基本设定
time = joint.time; % 时间数组

% 数据集
ankle_pitch = joint.ankle_pitch;
knee_pitch = joint.knee_pitch;
hip_pitch = joint.hip_pitch;

base_pitch = joint.base_pitch;
base_roll = joint.base_roll;
base_yaw = joint.base_yaw;

% 配色方案
colors = [0, 0.4470, 0.7410;      % 蓝色
          0.8500, 0.3250, 0.0980; % 红橙色
          0.5020, 0.5020, 0.5020]; % 火山灰


% 定义线条样式
lineStyles = {'-', '-', '-'};

% 定义xy轴的上下限
xLimits = [3 7.3]; % 假设x轴以time数组的最小和最大值为界
yLimitsJoints = [min([ankle_pitch; knee_pitch; hip_pitch])-0.05 max([ankle_pitch; knee_pitch; hip_pitch])+0.05]; % 联合最小和最大值
yLimitsBase = [min([base_pitch; base_roll; base_yaw])-0.01 max([base_pitch; base_roll; base_yaw])+0.01]; % 底座最小和最大值

% 开始绘图
figure;

% 绘制第一个图：曲线A、B、C
subplot(2, 1, 1);
hold on;
plot(time, ankle_pitch, 'LineWidth', 3, 'Color', colors(1,:), 'LineStyle', lineStyles{1}, 'DisplayName', 'ankle pitch ' );
plot(time, knee_pitch, 'LineWidth', 3, 'Color', colors(3,:), 'LineStyle', lineStyles{2}, 'DisplayName', 'knee pitch ' );
plot(time, hip_pitch, 'LineWidth', 3, 'Color', colors(2,:), 'LineStyle', lineStyles{3}, 'DisplayName', 'hip pitch ' );

hold off;
xlabel('Time (s)', 'FontSize', 24);
ylabel({'Joints Pitch'; '(radians)'}, 'FontSize', 24);
xlim(xLimits);
ylim(yLimitsJoints);
set(gca, 'FontSize', 24, 'Layer', 'top');
grid off;
legend('show', 'Location', 'northeast');

% 绘制第二个图：曲线D、E、F
subplot(2, 1, 2);
hold on;
plot(time, base_pitch, 'LineWidth', 3, 'Color', colors(1,:), 'LineStyle', lineStyles{1}, 'DisplayName', 'body roll ' );
plot(time, base_roll, 'LineWidth', 3, 'Color', colors(3,:), 'LineStyle', lineStyles{2}, 'DisplayName', 'body pitch ' );
plot(time, base_yaw, 'LineWidth', 3, 'Color', colors(2,:), 'LineStyle', lineStyles{3}, 'DisplayName', 'body yaw ' );
hold off;
xlabel('Time (s)', 'FontSize', 24);
ylabel({'Body Orientation'; '(radians)'}, 'FontSize', 24);
xlim(xLimits);
ylim(yLimitsBase);
set(gca, 'FontSize', 24, 'Layer', 'top');
grid off;
legend('show', 'Location', 'northeast');

% 美化整个图像的布局
set(gcf, 'Position', [100, 100, 700, 500]); % 调整图形窗口的位置和大小

% 设置整个图像的背景色为白色
set(gcf, 'Color', 'white');
