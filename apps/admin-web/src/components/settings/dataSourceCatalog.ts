export interface DataSourceFieldOption {
  key: string;
  labelKey: string;
  secret?: boolean;
  required?: boolean;
  default?: string;
}

export interface DataSourceProviderOption {
  key: string;
  name: string;
  descKey: string;
  fields: DataSourceFieldOption[];
  requireAnyOf?: string[];
}

const field = (key: string, secret = false, required = true, defaultValue = ''): DataSourceFieldOption => ({
  key,
  labelKey: `datasources.field.${key}`,
  secret,
  required,
  default: defaultValue,
});

/** Available data source providers, in display order. Mirrors the admin-api catalog. */
export const dataSourceProviders: DataSourceProviderOption[] = [
  {
    key: 'confluence',
    name: 'Confluence',
    descKey: 'datasources.provider.confluence.desc',
    fields: [
      field('baseUrl', false, true, 'https://your-domain.atlassian.net/wiki'),
      field('username'),
      field('apiToken', true),
      field('spaceKeys', false, false),
    ],
  },
  {
    key: 'notion',
    name: 'Notion',
    descKey: 'datasources.provider.notion.desc',
    fields: [field('integrationToken', true), field('databaseId', false, false)],
  },
  {
    key: 'google_drive',
    name: 'Google Drive',
    descKey: 'datasources.provider.google_drive.desc',
    fields: [field('clientId'), field('clientSecret', true), field('refreshToken', true), field('folderId', false, false)],
  },
  {
    key: 'gmail',
    name: 'Gmail',
    descKey: 'datasources.provider.gmail.desc',
    fields: [field('clientId'), field('clientSecret', true), field('refreshToken', true), field('mailbox', false, false)],
  },
  {
    key: 'google_cloud_storage',
    name: 'Google Cloud Storage',
    descKey: 'datasources.provider.google_cloud_storage.desc',
    fields: [field('bucket'), field('projectId'), field('credentialsJson', true), field('prefix', false, false)],
  },
  {
    key: 'oracle_storage',
    name: 'Oracle Storage',
    descKey: 'datasources.provider.oracle_storage.desc',
    fields: [field('namespace'), field('bucket'), field('region'), field('accessKey'), field('secretKey', true)],
  },
  {
    key: 's3',
    name: 'S3',
    descKey: 'datasources.provider.s3.desc',
    fields: [
      field('bucket'),
      field('region'),
      field('accessKeyId'),
      field('secretAccessKey', true),
      field('endpoint', false, false),
      field('prefix', false, false),
    ],
  },
  {
    key: 'r2',
    name: 'R2',
    descKey: 'datasources.provider.r2.desc',
    fields: [field('bucket'), field('accountId'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'jira',
    name: 'Jira',
    descKey: 'datasources.provider.jira.desc',
    fields: [field('baseUrl', false, true, 'https://your-domain.atlassian.net'), field('email'), field('apiToken', true), field('projectKeys', false, false)],
  },
  {
    key: 'box',
    name: 'Box',
    descKey: 'datasources.provider.box.desc',
    fields: [field('clientId'), field('clientSecret', true), field('accessToken', true)],
  },
  {
    key: 'dropbox',
    name: 'Dropbox',
    descKey: 'datasources.provider.dropbox.desc',
    fields: [field('accessToken', true), field('folderPath', false, false)],
  },
  {
    key: 'bitbucket',
    name: 'Bitbucket',
    descKey: 'datasources.provider.bitbucket.desc',
    fields: [field('workspace'), field('username'), field('appPassword', true)],
  },
  {
    key: 'gitlab',
    name: 'GitLab',
    descKey: 'datasources.provider.gitlab.desc',
    fields: [field('baseUrl', false, true, 'https://gitlab.com'), field('accessToken', true), field('projectIds', false, false)],
  },
  {
    key: 'github',
    name: 'GitHub',
    descKey: 'datasources.provider.github.desc',
    fields: [field('accessToken', true), field('baseUrl', false, false, 'https://api.github.com'), field('repositories', false, false)],
  },
  {
    key: 'moodle',
    name: 'Moodle',
    descKey: 'datasources.provider.moodle.desc',
    fields: [field('baseUrl'), field('token', true), field('courseIds', false, false)],
  },
  {
    key: 'discord',
    name: 'Discord',
    descKey: 'datasources.provider.discord.desc',
    fields: [field('guildId'), field('botToken', true)],
  },
  {
    key: 'zendesk',
    name: 'Zendesk',
    descKey: 'datasources.provider.zendesk.desc',
    fields: [field('subdomain'), field('email'), field('apiToken', true)],
  },
  {
    key: 'webdav',
    name: 'WebDAV',
    descKey: 'datasources.provider.webdav.desc',
    fields: [field('baseUrl'), field('username', false, false), field('password', true, false), field('remotePath', false, false)],
  },
  {
    key: 'airtable',
    name: 'Airtable',
    descKey: 'datasources.provider.airtable.desc',
    fields: [field('apiKey', true), field('baseId'), field('tableName', false, false)],
  },
  {
    key: 'asana',
    name: 'Asana',
    descKey: 'datasources.provider.asana.desc',
    fields: [field('accessToken', true), field('workspaceId')],
  },
  {
    key: 'imap',
    name: 'IMAP',
    descKey: 'datasources.provider.imap.desc',
    fields: [field('host'), field('port', false, true, '993'), field('username'), field('password', true), field('mailboxes', false, false)],
  },
  {
    key: 'lark',
    name: 'Lark',
    descKey: 'datasources.provider.lark.desc',
    fields: [field('appId'), field('appSecret', true), field('folderToken', false, false)],
  },
  {
    key: 'dingtalk_ai_table',
    name: 'Dingtalk AI Table',
    descKey: 'datasources.provider.dingtalk_ai_table.desc',
    fields: [field('appKey'), field('appSecret', true), field('baseId'), field('tableId', false, false)],
  },
  {
    key: 'seafile',
    name: 'SeaFile',
    descKey: 'datasources.provider.seafile.desc',
    fields: [field('serverUrl'), field('username'), field('password', true), field('libraryId', false, false)],
  },
  {
    key: 'mysql',
    name: 'MySQL',
    descKey: 'datasources.provider.mysql.desc',
    fields: [field('host'), field('port', false, true, '3306'), field('database'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'postgresql',
    name: 'PostgreSQL',
    descKey: 'datasources.provider.postgresql.desc',
    fields: [field('host'), field('port', false, true, '5432'), field('database'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'bigquery',
    name: 'BigQuery',
    descKey: 'datasources.provider.bigquery.desc',
    fields: [field('projectId'), field('datasetId'), field('credentialsJson', true), field('query', false, false)],
  },
  {
    key: 'rest_api',
    name: 'REST API',
    descKey: 'datasources.provider.rest_api.desc',
    fields: [
      field('baseUrl'),
      field('authHeader', false, false, 'Authorization'),
      field('authToken', true, false),
      field('headers', false, false),
      field('params', false, false),
    ],
  },
  {
    key: 'rss',
    name: 'RSS',
    descKey: 'datasources.provider.rss.desc',
    fields: [field('feedUrl')],
  },
  {
    key: 'onedrive',
    name: 'OneDrive',
    descKey: 'datasources.provider.onedrive.desc',
    fields: [field('clientId'), field('clientSecret', true), field('refreshToken', true), field('driveId', false, false), field('folderId', false, false)],
  },
  {
    key: 'outlook',
    name: 'Outlook',
    descKey: 'datasources.provider.outlook.desc',
    fields: [field('clientId'), field('clientSecret', true), field('refreshToken', true), field('mailbox', false, false)],
  },
  {
    key: 'salesforce',
    name: 'Salesforce',
    descKey: 'datasources.provider.salesforce.desc',
    fields: [field('instanceUrl'), field('clientId'), field('clientSecret', true), field('refreshToken', true), field('soql', false, false)],
  },
  {
    key: 'azure_blob_storage',
    name: 'Azure Blob Storage',
    descKey: 'datasources.provider.azure_blob_storage.desc',
    requireAnyOf: ['connectionString', 'accountKey', 'sasToken'],
    fields: [
      field('accountName', false, false),
      field('container'),
      field('connectionString', true, false),
      field('accountKey', true, false),
      field('sasToken', true, false),
    ],
  },
  {
    key: 'microsoft_teams',
    name: 'Microsoft Teams',
    descKey: 'datasources.provider.microsoft_teams.desc',
    fields: [field('tenantId'), field('clientId'), field('clientSecret', true), field('teamId', false, false), field('channelId', false, false)],
  },
  {
    key: 'slack',
    name: 'Slack',
    descKey: 'datasources.provider.slack.desc',
    fields: [field('botToken', true), field('channelIds', false, false)],
  },
  {
    key: 'sharepoint',
    name: 'SharePoint',
    descKey: 'datasources.provider.sharepoint.desc',
    fields: [field('tenantId'), field('clientId'), field('clientSecret', true), field('siteUrl'), field('libraryName', false, false)],
  },
  {
    key: 'oracle_db',
    name: 'Oracle Database',
    descKey: 'datasources.provider.oracle_db.desc',
    fields: [field('host'), field('port', false, true, '1521'), field('serviceName'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'sql_server',
    name: 'SQL Server',
    descKey: 'datasources.provider.sql_server.desc',
    fields: [field('host'), field('port', false, true, '1433'), field('database'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'mongodb',
    name: 'MongoDB',
    descKey: 'datasources.provider.mongodb.desc',
    fields: [field('uri', true), field('database', false, false), field('collection', false, false)],
  },
  {
    key: 'redis',
    name: 'Redis',
    descKey: 'datasources.provider.redis.desc',
    fields: [field('host'), field('port', false, true, '6379'), field('password', true, false), field('db', false, false, '0'), field('keyPattern', false, false)],
  },
  {
    key: 'mariadb',
    name: 'MariaDB',
    descKey: 'datasources.provider.mariadb.desc',
    fields: [field('host'), field('port', false, true, '3306'), field('database'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'clickhouse',
    name: 'ClickHouse',
    descKey: 'datasources.provider.clickhouse.desc',
    fields: [field('host'), field('port', false, true, '8123'), field('database'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'snowflake',
    name: 'Snowflake',
    descKey: 'datasources.provider.snowflake.desc',
    fields: [
      field('account'),
      field('warehouse', false, false),
      field('database'),
      field('schema', false, false),
      field('role', false, false),
      field('username'),
      field('password', true),
      field('query', false, false),
    ],
  },
  {
    key: 'elasticsearch',
    name: 'Elasticsearch',
    descKey: 'datasources.provider.elasticsearch.desc',
    fields: [field('baseUrl'), field('index'), field('username', false, false), field('password', true, false), field('apiKey', true, false)],
  },
  {
    key: 'dameng',
    name: 'Dameng',
    descKey: 'datasources.provider.dameng.desc',
    fields: [field('host'), field('port', false, true, '5236'), field('schema'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'oceanbase',
    name: 'OceanBase',
    descKey: 'datasources.provider.oceanbase.desc',
    fields: [field('host'), field('port', false, true, '2881'), field('tenant'), field('database'), field('username'), field('password', true), field('query', false, false)],
  },
  {
    key: 'sqlite',
    name: 'SQLite',
    descKey: 'datasources.provider.sqlite.desc',
    fields: [field('filePath'), field('query', false, false)],
  },
  {
    key: 'oss',
    name: 'Alibaba Cloud OSS',
    descKey: 'datasources.provider.oss.desc',
    fields: [field('bucket'), field('endpoint'), field('accessKeyId'), field('accessKeySecret', true), field('prefix', false, false)],
  },
  {
    key: 'tencent_cos',
    name: 'Tencent Cloud COS',
    descKey: 'datasources.provider.tencent_cos.desc',
    fields: [field('bucket'), field('region'), field('secretId'), field('secretKey', true), field('prefix', false, false)],
  },
  {
    key: 'huawei_obs',
    name: 'Huawei Cloud OBS',
    descKey: 'datasources.provider.huawei_obs.desc',
    fields: [field('bucket'), field('endpoint'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'baidu_bos',
    name: 'Baidu Cloud BOS',
    descKey: 'datasources.provider.baidu_bos.desc',
    fields: [field('bucket'), field('endpoint'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'qiniu_kodo',
    name: 'Qiniu Kodo',
    descKey: 'datasources.provider.qiniu_kodo.desc',
    fields: [field('bucket'), field('domain'), field('accessKey'), field('secretKey', true), field('prefix', false, false)],
  },
  {
    key: 'volcengine_tos',
    name: 'Volcengine TOS',
    descKey: 'datasources.provider.volcengine_tos.desc',
    fields: [field('bucket'), field('endpoint'), field('region'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'jdcloud_oss',
    name: 'JD Cloud OSS',
    descKey: 'datasources.provider.jdcloud_oss.desc',
    fields: [field('bucket'), field('endpoint'), field('region'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'ks3',
    name: 'Kingsoft Cloud KS3',
    descKey: 'datasources.provider.ks3.desc',
    fields: [field('bucket'), field('endpoint'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'ucloud_us3',
    name: 'UCloud US3',
    descKey: 'datasources.provider.ucloud_us3.desc',
    fields: [field('bucket'), field('endpoint'), field('region'), field('publicKey'), field('privateKey', true), field('prefix', false, false)],
  },
  {
    key: 'minio',
    name: 'MinIO',
    descKey: 'datasources.provider.minio.desc',
    fields: [field('endpoint'), field('bucket'), field('accessKeyId'), field('secretAccessKey', true), field('region', false, false), field('prefix', false, false)],
  },
  {
    key: 'ibm_cos',
    name: 'IBM Cloud Object Storage',
    descKey: 'datasources.provider.ibm_cos.desc',
    fields: [field('endpoint'), field('bucket'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'backblaze_b2',
    name: 'Backblaze B2',
    descKey: 'datasources.provider.backblaze_b2.desc',
    fields: [field('endpoint'), field('bucket'), field('applicationKeyId'), field('applicationKey', true), field('prefix', false, false)],
  },
  {
    key: 'digitalocean_spaces',
    name: 'DigitalOcean Spaces',
    descKey: 'datasources.provider.digitalocean_spaces.desc',
    fields: [field('bucket'), field('region'), field('accessKeyId'), field('secretAccessKey', true), field('prefix', false, false)],
  },
  {
    key: 'wasabi',
    name: 'Wasabi',
    descKey: 'datasources.provider.wasabi.desc',
    fields: [field('bucket'), field('region'), field('accessKeyId'), field('secretAccessKey', true), field('endpoint', false, false), field('prefix', false, false)],
  },
];

export function findDataSourceProvider(key: string): DataSourceProviderOption | undefined {
  return dataSourceProviders.find((item) => item.key === key);
}
