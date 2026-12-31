import { RequestHandler } from 'express';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { env } from '../config/env';
import { User } from '../models';
import * as s from '../utils/schemas';

const sign = (id: string, role: string) => jwt.sign({ id, role }, env.jwtSecret, { expiresIn: '1d' });

export const register: RequestHandler = async (req, res) => {
  const { name, email, password } = s.register.parse(req.body);
  const user = await User.create({ name, email, passwordHash: await bcrypt.hash(password, 10) });
  res.status(201).json({ token: sign(user.id, user.role) });
};
export const login: RequestHandler = async (req, res) => {
  const { email, password } = s.login.parse(req.body);
  const user = await User.findOne({ email: email.toLowerCase() }).select('+passwordHash');
  if (!user || !(await bcrypt.compare(password, user.passwordHash)))
    return void res.status(401).json({ error: 'Wrong email or password' });
  res.json({ token: sign(user.id, user.role) });
};
