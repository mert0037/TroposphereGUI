%% Explore an existing ART result file
% Learning exercise: read saved delays, not run a new ray-tracing calculation.
% Input angles are in radians and delay values are in metres.

%% Select a file
% Locate the original sample folder relative to this script.
learningFolder = fileparts(mfilename('fullpath'));
projectFolder = fileparts(learningFolder);
baseFolder = fileparts(projectFolder);
sampleFolder = fullfile(baseFolder, 'ART', 'OUTPUT', 'sample');

[fileName, folderPath] = uigetfile(fullfile(sampleFolder, '*.art'), 'Select an ART result file');
if isequal(fileName, 0)
    disp('File selection cancelled. No data were read.');
    return
end
filePath = fullfile(folderPath, fileName);

%% Read the 29 columns
% Columns 8 (station) and 11 (source) contain text; all others are numeric.
formatSpec = [repmat('%f', 1, 7), '%s', ...
              repmat('%f', 1, 2), '%s', repmat('%f', 1, 18)];
fileId = fopen(filePath, 'r');
if fileId == -1
    error('ART:OpenFailed', 'Cannot open file: %s', filePath);
end

% Close the file even if parsing fails.
try
    columnData = textscan(fileId, formatSpec, ...
        'CommentStyle', '%', 'ReturnOnError', false);
catch readError
    fclose(fileId);
    rethrow(readError);
end
fclose(fileId);

rowCounts = cellfun(@numel, columnData);
if numel(columnData) ~= 29 || any(rowCounts ~= rowCounts(1)) || rowCounts(1) == 0
    error('ART:InvalidData', 'Expected nonempty records with 29 columns.');
end

%% Assign descriptive column names and units
% ART includes geometric bending in SHD_m and STD_m already.
columnNames = {'ScanNumber', 'MJD', 'Year', 'DayOfYear', ...
    'Hour', 'Minute', 'Second', 'Station', 'Azimuth_rad', ...
    'TargetElevation_rad', 'Source', 'MeasuredTemperature_C', ...
    'MeasuredPressure_hPa', 'MeasuredWaterVaporPressure_hPa', ...
    'ZTD_m', 'ZHD_m', 'ZWD_m', 'STD_m', 'SHD_m', 'SWD_m', ...
    'StationElevation_rad', 'TracedElevation_rad', 'GeometricBending_m', ...
    'TotalMappingFactor', 'HydrostaticMappingFactor', 'WetMappingFactor', ...
    'ModelTemperature_C', 'ModelPressure_hPa', 'ModelWaterVaporPressure_hPa'};
results = table(columnData{:}, 'VariableNames', columnNames);

%% Display a short preview
fprintf('Loaded %d records and %d columns from %s\n', ...
    height(results), width(results), fileName);
previewColumns = {'Station', 'ZTD_m', 'ZWD_m', 'STD_m', 'SWD_m'};
disp(results(1:min(5, height(results)), previewColumns));
