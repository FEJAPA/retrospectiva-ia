import React from 'react';
import {Composition} from 'remotion';
import {Retrospectiva, calcularMetadados} from './Retrospectiva';

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Retrospectiva"
    component={Retrospectiva}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={2280}
    defaultProps={{}}
    calculateMetadata={calcularMetadados}
  />
);
