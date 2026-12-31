function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Missing environment variable: ${name}`);
  return value;
}
export const env = {
  port: Number(process.env.PORT ?? 5000),
  mongoUri: required('MONGODB_URI'),
  jwtSecret: required('JWT_SECRET'),
  aiApiKey: required('AI_API_KEY'),
  clientUrl: process.env.CLIENT_URL ?? 'http://localhost:5173',
};
