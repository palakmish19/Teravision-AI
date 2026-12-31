import mongoose from 'mongoose';
import { readFileSync } from 'node:fs';
import { env } from './config/env';
import { Alert, RiskZone, Shelter } from './models';

async function main() {
  const data = JSON.parse(readFileSync('../sample_data/seed.json', 'utf8'));
  await mongoose.connect(env.mongoUri);
  if (await Shelter.countDocuments()) console.log('Data already exists, nothing added');
  else {
    await Shelter.insertMany(data.shelters);
    await RiskZone.insertMany(data.riskZones);
    await Alert.insertMany(data.alerts);
    console.log('Sample data added');
  }
  await mongoose.disconnect();
}
main().catch((err) => { console.error(err); process.exit(1); });
